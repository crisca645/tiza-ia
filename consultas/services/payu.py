import calendar
import hashlib
import hmac
import re
from collections.abc import Mapping
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.utils import timezone

from consultas.models import PayUTransaction, PaymentAttempt, Subscription
from consultas.services.payu_config import (
    ConfiguracionPayU,
    obtener_configuracion_payu,
)

URL_CHECKOUT_SANDBOX = (
    "https://sandbox.checkout.payulatam.com/ppp-web-gateway-payu/"
)


def formato_importe_payu(importe: Decimal) -> str:
    return format(importe.quantize(Decimal("0.01")), "f")


def construir_formulario_checkout(
    intento: PaymentAttempt,
    nombre_comprador: str,
    correo_comprador: str,
    configuracion: ConfiguracionPayU | None = None,
) -> tuple[str, dict[str, str]]:
    configuracion = configuracion or obtener_configuracion_payu("checkout")
    importe = formato_importe_payu(intento.expected_amount)
    cadena_firma = "~".join(
        (
            configuracion.api_key,
            configuracion.merchant_id,
            intento.reference_sale,
            importe,
            intento.currency,
        )
    )
    # PayU WebCheckout: hash simple SHA256 de la cadena documentada
    # (no HMAC). Verificado con el ejemplo oficial de PayU.
    firma = hashlib.sha256(cadena_firma.encode("utf-8")).hexdigest()

    campos = {
        "merchantId": configuracion.merchant_id,
        "accountId": configuracion.account_id,
        "description": f"Suscripción Tiza.ia - Plan {intento.plan.name}",
        "referenceCode": intento.reference_sale,
        "amount": importe,
        "tax": "0",
        "taxReturnBase": "0",
        "currency": intento.currency,
        "signature": firma,
        "algorithmSignature": "SHA256",
        "buyerFullName": nombre_comprador,
        "buyerEmail": correo_comprador,
        "confirmationUrl": configuracion.confirmation_url,
        "test": "1" if configuracion.environment == "sandbox" else "0",
    }
    if not configuracion.response_url_local:
        campos["responseUrl"] = configuracion.response_url

    destino = (
        URL_CHECKOUT_SANDBOX
        if configuracion.environment == "sandbox"
        else configuracion.production_url
    )
    return destino, campos


def normalizar_valor_confirmacion(valor: str) -> tuple[Decimal, str]:
    if (
        not isinstance(valor, str)
        or len(valor) > 32
        or re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", valor) is None
    ):
        raise ValueError("El importe de confirmación no es válido.")
    try:
        importe = Decimal(valor)
        if not importe.is_finite() or importe <= 0:
            raise ValueError("El importe de confirmación no es válido.")
        importe_dos_decimales = importe.quantize(Decimal("0.01"))
    except InvalidOperation as error:
        raise ValueError("El importe de confirmación no es válido.") from error

    if importe != importe_dos_decimales:
        raise ValueError("El importe de confirmación no es válido.")

    if importe_dos_decimales % Decimal("0.10") == 0:
        texto_normalizado = format(importe_dos_decimales, ".1f")
    else:
        texto_normalizado = format(importe_dos_decimales, ".2f")
    return importe_dos_decimales, texto_normalizado


def verificar_firma_confirmacion(
    datos: Mapping[str, str],
    configuracion: ConfiguracionPayU,
) -> bool:
    campos = (
        "merchant_id",
        "reference_sale",
        "value",
        "currency",
        "state_pol",
        "sign",
    )
    if any(not isinstance(datos.get(campo), str) for campo in campos):
        return False

    try:
        _, importe_normalizado = normalizar_valor_confirmacion(datos["value"])
    except ValueError:
        return False

    firma_recibida = datos["sign"]
    if (
        len(firma_recibida) not in (32, 64)
        or any(caracter not in "0123456789abcdefABCDEF" for caracter in firma_recibida)
    ):
        return False

    cadena = "~".join(
        (
            configuracion.api_key,
            datos["merchant_id"],
            datos["reference_sale"],
            importe_normalizado,
            datos["currency"],
            datos["state_pol"],
        )
    )
    cadena_bytes = cadena.encode("utf-8")
    if len(firma_recibida) == 32:
        # PayU confirma por defecto con hash simple MD5.
        firma_esperada = hashlib.md5(cadena_bytes).hexdigest()
    else:
        # SHA256 simple (como PayU) o HMAC-SHA256 con el secreto configurado.
        simple = hashlib.sha256(cadena_bytes).hexdigest()
        con_secreto = hmac.new(
            configuracion.confirmation_secret.encode("utf-8"),
            cadena_bytes,
            hashlib.sha256,
        ).hexdigest()
        firma_minuscula = firma_recibida.lower()
        if hmac.compare_digest(simple, firma_minuscula):
            return True
        firma_esperada = con_secreto
    return hmac.compare_digest(firma_esperada, firma_recibida.lower())


def _sumar_meses(fecha, meses: int):
    mes_total = fecha.month - 1 + meses
    anio = fecha.year + mes_total // 12
    mes = mes_total % 12 + 1
    dia = min(fecha.day, calendar.monthrange(anio, mes)[1])
    return fecha.replace(year=anio, month=mes, day=dia)


def _crear_suscripcion(intento: PaymentAttempt):
    ahora = timezone.now()
    en_curso = list(
        Subscription.objects.filter(
            user=intento.user,
            starts_at__lte=ahora,
            ends_at__gt=ahora,
        ).select_related("plan")
    )
    if en_curso and intento.plan.price > max(s.plan.price for s in en_curso):
        # Mejora a un plan de mayor precio: empieza de inmediato y reemplaza
        # el tiempo que quedaba del plan en curso, sin reembolso.
        for periodo in en_curso:
            periodo.ends_at = max(ahora, periodo.starts_at + timedelta(seconds=1))
            periodo.save(update_fields=["ends_at"])
        Subscription.objects.create(
            user=intento.user,
            plan=intento.plan,
            payment_attempt=intento,
            starts_at=ahora,
            ends_at=_sumar_meses(ahora, intento.plan.period_months),
            status=Subscription.Status.ACTIVE,
        )
        return
    ultimo_periodo = (
        Subscription.objects.filter(user=intento.user)
        .order_by("-ends_at")
        .first()
    )
    inicio = (
        max(ahora, ultimo_periodo.ends_at)
        if ultimo_periodo is not None
        else ahora
    )
    fin = _sumar_meses(inicio, intento.plan.period_months)
    estado = (
        Subscription.Status.ACTIVE
        if inicio <= ahora
        else Subscription.Status.SCHEDULED
    )
    Subscription.objects.create(
        user=intento.user,
        plan=intento.plan,
        payment_attempt=intento,
        starts_at=inicio,
        ends_at=fin,
        status=estado,
    )


def procesar_confirmacion_payu(
    datos: Mapping[str, str],
    configuracion: ConfiguracionPayU | None = None,
) -> str:
    configuracion = configuracion or obtener_configuracion_payu("confirmacion")
    campos_requeridos = (
        "merchant_id",
        "reference_sale",
        "value",
        "currency",
        "state_pol",
        "sign",
        "transaction_id",
    )
    if any(
        not isinstance(datos.get(campo), str) or not datos[campo]
        for campo in campos_requeridos
    ):
        raise ValueError("La confirmación no es válida.")
    if (
        len(datos["transaction_id"]) > 36
        or len(datos["reference_sale"]) > 255
        or len(datos.get("reference_pol", "")) > 255
        or not datos["state_pol"]
        or any(caracter not in "0123456789" for caracter in datos["state_pol"])
    ):
        raise ValueError("La confirmación no es válida.")
    if datos["merchant_id"] != configuracion.merchant_id:
        raise ValueError("La confirmación no es válida.")
    if not verificar_firma_confirmacion(datos, configuracion):
        raise ValueError("La confirmación no es válida.")

    importe, _ = normalizar_valor_confirmacion(datos["value"])
    resultado = {
        "4": PaymentAttempt.Status.APPROVED,
        "6": PaymentAttempt.Status.REJECTED,
        "5": PaymentAttempt.Status.EXPIRED,
    }.get(datos["state_pol"], PaymentAttempt.Status.PENDING)

    intento_id = None
    try:
        with transaction.atomic():
            intento = (
                PaymentAttempt.objects.select_for_update()
                .select_related("plan", "user")
                .filter(reference_sale=datos["reference_sale"])
                .first()
            )
            if (
                intento is None
                or importe != intento.expected_amount
                or datos["currency"] != intento.currency
                or datos["currency"] != intento.plan.currency
            ):
                raise ValueError("La confirmación no es válida.")
            intento_id = intento.pk

            transaccion_existente = PayUTransaction.objects.filter(
                transaction_id=datos["transaction_id"]
            ).first()
            if transaccion_existente is not None:
                if transaccion_existente.payment_attempt_id != intento.pk:
                    raise ValueError("La confirmación no es válida.")
                return "duplicate"

            PayUTransaction.objects.create(
                payment_attempt=intento,
                transaction_id=datos["transaction_id"],
                reference_pol=datos.get("reference_pol") or None,
                provider_state=datos["state_pol"],
                amount=importe,
                currency=datos["currency"],
                signature_verified=True,
            )

            if resultado == PaymentAttempt.Status.APPROVED:
                if not Subscription.objects.filter(payment_attempt=intento).exists():
                    _crear_suscripcion(intento)
                intento.status = PaymentAttempt.Status.APPROVED
            elif intento.status != PaymentAttempt.Status.APPROVED:
                intento.status = resultado
            intento.save(update_fields=["status", "updated_at"])
    except IntegrityError:
        transaccion_existente = PayUTransaction.objects.filter(
            transaction_id=datos["transaction_id"]
        ).first()
        if (
            transaccion_existente is not None
            and transaccion_existente.payment_attempt_id == intento_id
        ):
            return "duplicate"
        raise ValueError("La confirmación no es válida.") from None

    return resultado
