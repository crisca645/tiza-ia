import logging
import uuid
from decimal import Decimal
from urllib.parse import urlencode

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse, HttpResponseNotFound
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from consultas.models import ExternalIdentity, PaymentAttempt, Plan
from consultas.services.encryption import (
    EncryptedValueError,
    EncryptionConfigurationError,
)
from consultas.services import suscripciones
from consultas.services.payu import (
    construir_formulario_checkout,
    procesar_confirmacion_payu,
)
from consultas.services.payu_config import obtener_configuracion_payu
from consultas.services.simulador_pago import (
    confirmar_simulacion,
    es_intento_simulado,
    nueva_referencia,
    simulador_habilitado,
)

logger = logging.getLogger(__name__)


def _redireccion_login(request: HttpRequest) -> HttpResponse:
    destino = (
        f"{reverse('consultas:login')}?"
        f"{urlencode({'next': request.get_full_path()})}"
    )
    return redirect(destino)


def _precio_visible(precio: Decimal) -> str:
    importe = format(precio.quantize(Decimal("1")), ",").replace(",", ".")
    return f"${importe} COP/mes"


def _error_inicio_pago(
    request: HttpRequest,
    mensaje: str,
    estado: int,
    destino: str,
    texto_enlace: str,
) -> HttpResponse:
    return render(
        request,
        "consultas/error_pago.html",
        {
            "mensaje": mensaje,
            "enlace_url": reverse(destino),
            "texto_enlace": texto_enlace,
        },
        status=estado,
    )


@require_GET
def catalogo_planes(request: HttpRequest) -> HttpResponse:
    if not request.user.is_authenticated:
        return _redireccion_login(request)

    planes = [
        {"plan": plan, "precio_visible": _precio_visible(plan.price)}
        for plan in Plan.objects.filter(is_active=True)
    ]
    return render(
        request,
        "consultas/planes.html",
        {
            "planes": planes,
            "suscripcion": suscripciones.estado_suscripcion(request.user),
        },
    )


@require_POST
def iniciar_pago(request: HttpRequest, plan_slug: str) -> HttpResponse:
    if not request.user.is_authenticated:
        return _redireccion_login(request)
    if not request.user.is_active:
        return _error_inicio_pago(
            request,
            "La cuenta no tiene acceso activo.",
            403,
            "consultas:planes",
            "Volver a los planes",
        )

    plan = Plan.objects.filter(slug=plan_slug, is_active=True).first()
    if plan is None:
        return _error_inicio_pago(
            request,
            "El plan elegido no está disponible.",
            404,
            "consultas:planes",
            "Ver los planes disponibles",
        )

    if simulador_habilitado():
        intento = PaymentAttempt.objects.create(
            user=request.user,
            plan=plan,
            reference_sale=nueva_referencia(),
            expected_amount=plan.price,
            currency=plan.currency,
            environment=PaymentAttempt.Environment.SANDBOX,
        )
        return redirect(
            reverse(
                "consultas:simulador_pago",
                kwargs={"referencia": intento.reference_sale},
            )
        )

    try:
        identidad = request.user.external_identity
        nombre = identidad.name.strip()
        correo = identidad.email.strip()
    except ExternalIdentity.DoesNotExist:
        return _error_inicio_pago(
            request,
            "No encontramos tu perfil de identidad. Completa tu perfil para agregar tu nombre y correo electrónico antes de iniciar el pago.",
            400,
            "consultas:perfil",
            "Completar mi perfil",
        )
    except (EncryptionConfigurationError, EncryptedValueError):
        logger.warning("payment_checkout_failed code=protection_unavailable")
        return _error_inicio_pago(
            request,
            "No se puede procesar la información protegida en este momento.",
            503,
            "consultas:perfil",
            "Volver a mi perfil",
        )

    faltantes = []
    if not nombre:
        faltantes.append("el nombre")
    if not correo:
        faltantes.append("el correo electrónico")
    if faltantes:
        if len(faltantes) == 2:
            mensaje = (
                "Faltan el nombre y el correo electrónico en tu perfil. "
                "Complétalos antes de iniciar el pago."
            )
        else:
            mensaje = (
                f"Falta {faltantes[0]} en tu perfil. "
                "Complétalo antes de iniciar el pago."
            )
        return _error_inicio_pago(
            request,
            mensaje,
            400,
            "consultas:perfil",
            "Completar mi perfil",
        )

    try:
        configuracion = obtener_configuracion_payu("checkout")
    except ImproperlyConfigured:
        logger.warning("payment_checkout_failed code=configuration")
        return _error_inicio_pago(
            request,
            "Los pagos no están configurados. Inténtalo más tarde.",
            503,
            "consultas:planes",
            "Volver a los planes",
        )

    intento = PaymentAttempt.objects.create(
        user=request.user,
        plan=plan,
        reference_sale=f"TIZA-{uuid.uuid4().hex}",
        expected_amount=plan.price,
        currency=plan.currency,
        environment=configuracion.environment,
    )
    destino, campos = construir_formulario_checkout(
        intento,
        nombre,
        correo,
        configuracion=configuracion,
    )
    return render(
        request,
        "consultas/planes.html",
        {
            "checkout_url": destino,
            "campos": campos,
            "plan": plan,
            "retorno_manual": configuracion.response_url_local,
        },
    )


@require_http_methods(["GET", "POST"])
def simulador_pago(request: HttpRequest, referencia: str) -> HttpResponse:
    if not simulador_habilitado():
        return HttpResponseNotFound("No encontrado.")
    if not request.user.is_authenticated:
        return _redireccion_login(request)

    intento = (
        PaymentAttempt.objects.filter(reference_sale=referencia, user=request.user)
        .select_related("plan")
        .first()
    )
    if intento is None or not es_intento_simulado(intento):
        return HttpResponseNotFound("No encontrado.")

    if request.method == "POST":
        try:
            confirmar_simulacion(intento, request.POST.get("resultado", ""))
        except ValueError:
            return _error_inicio_pago(
                request,
                "No se pudo procesar la simulación de este pago.",
                400,
                "consultas:planes",
                "Volver a los planes",
            )
        destino = f"{reverse('consultas:retorno_pago')}?" + urlencode(
            {"referenceCode": intento.reference_sale}
        )
        return redirect(destino)

    return render(
        request,
        "consultas/simulador_pago.html",
        {
            "intento": intento,
            "precio_visible": _precio_visible(intento.expected_amount),
        },
    )


@require_GET
def retorno_pago(request: HttpRequest) -> HttpResponse:
    if not request.user.is_authenticated:
        return _redireccion_login(request)

    referencia = request.GET.get("referenceCode", "")
    intento = (
        PaymentAttempt.objects.filter(
            reference_sale=referencia,
            user=request.user,
        )
        .select_related("plan")
        .first()
    )
    if intento is None:
        return HttpResponseNotFound("No se encontró el resultado del pago.")

    if intento.status == PaymentAttempt.Status.PENDING:
        estado = "Pendiente de confirmación"
    else:
        estado = intento.get_status_display()

    if request.GET.get("lapResponseCode") == "ABANDONED_TRANSACTION":
        mensaje = (
            "El proceso de pago fue cancelado o abandonado en el navegador. "
            "El estado solo cambiará cuando llegue una confirmación verificada."
        )
    elif intento.status == PaymentAttempt.Status.PENDING:
        mensaje = "Esperamos la confirmación segura de PayU."
    else:
        mensaje = "Este resultado corresponde al estado confirmado y guardado."

    return render(
        request,
        "consultas/resultado_pago.html",
        {
            "intento": intento,
            "estado": estado,
            "mensaje": mensaje,
            "simulado": es_intento_simulado(intento),
        },
    )


@csrf_exempt
@require_POST
def confirmacion_payu(request: HttpRequest) -> HttpResponse:
    if request.content_type != "application/x-www-form-urlencoded":
        logger.warning("payment_confirmation_rejected code=content_type")
        return HttpResponse("Confirmación no válida.", status=400)

    campos = (
        "merchant_id",
        "reference_sale",
        "value",
        "currency",
        "state_pol",
        "sign",
        "transaction_id",
        "reference_pol",
    )
    if any(len(request.POST.getlist(campo)) > 1 for campo in campos):
        logger.warning("payment_confirmation_rejected code=duplicate_field")
        return HttpResponse("Confirmación no válida.", status=400)

    datos = {campo: request.POST.get(campo, "") for campo in campos}
    try:
        resultado = procesar_confirmacion_payu(datos)
    except ImproperlyConfigured:
        logger.warning("payment_confirmation_rejected code=configuration")
        return HttpResponse("Confirmación no válida.", status=503)
    except ValueError:
        logger.warning("payment_confirmation_rejected code=invalid")
        return HttpResponse("Confirmación no válida.", status=400)

    logger.info("payment_confirmation_processed code=%s", resultado)
    return HttpResponse("OK", content_type="text/plain", status=200)
