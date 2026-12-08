"""Pasarela de pago SIMULADA para desarrollo.

No contacta a PayU ni cobra dinero. Genera una confirmación firmada y la
procesa con el mismo código que usa la confirmación real de PayU, de modo
que el recorrido (plan -> pago -> confirmación -> suscripción) es el real.
"""
import hashlib
import hmac
import uuid

from django.conf import settings

from consultas.models import PaymentAttempt
from consultas.services.payu import (
    formato_importe_payu,
    normalizar_valor_confirmacion,
    procesar_confirmacion_payu,
)
from consultas.services.payu_config import ConfiguracionPayU

PREFIJO_REFERENCIA = "SIM-"
ESTADOS = {"aprobar": "4", "rechazar": "6", "expirar": "5"}


def simulador_habilitado() -> bool:
    return bool(
        getattr(settings, "PAYMENT_SIMULATOR_ENABLED", False)
        and (
            settings.DEBUG
            or getattr(settings, "PAYMENT_SIMULATOR_ALLOW_IN_PRODUCTION", False)
        )
    )


def nueva_referencia() -> str:
    return f"{PREFIJO_REFERENCIA}{uuid.uuid4().hex}"


def es_intento_simulado(intento: PaymentAttempt) -> bool:
    return intento.reference_sale.startswith(PREFIJO_REFERENCIA)


def configuracion_simulador() -> ConfiguracionPayU:
    # Clave derivada de SECRET_KEY: solo sirve para firmar simulaciones
    # locales y nunca coincide con credenciales reales de PayU.
    clave = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        b"tiza-simulador-pago",
        hashlib.sha256,
    ).hexdigest()
    return ConfiguracionPayU(
        environment="sandbox",
        merchant_id="SIMULADOR",
        account_id="SIMULADOR",
        api_key=clave,
        confirmation_secret=clave,
        response_url="",
        confirmation_url="",
        production_url="",
    )


def confirmar_simulacion(intento: PaymentAttempt, resultado: str) -> str:
    if not simulador_habilitado():
        raise ValueError("El simulador no está habilitado.")
    if resultado not in ESTADOS:
        raise ValueError("Resultado de simulación no válido.")
    if not es_intento_simulado(intento):
        raise ValueError("El intento no es una simulación.")
    if intento.status != PaymentAttempt.Status.PENDING:
        raise ValueError("El intento ya no está pendiente.")

    configuracion = configuracion_simulador()
    estado = ESTADOS[resultado]
    valor = formato_importe_payu(intento.expected_amount)
    _, valor_firmado = normalizar_valor_confirmacion(valor)
    cadena = "~".join(
        (
            configuracion.api_key,
            configuracion.merchant_id,
            intento.reference_sale,
            valor_firmado,
            intento.currency,
            estado,
        )
    )
    datos = {
        "merchant_id": configuracion.merchant_id,
        "reference_sale": intento.reference_sale,
        "value": valor,
        "currency": intento.currency,
        "state_pol": estado,
        "transaction_id": f"sim-{uuid.uuid4().hex[:24]}",
        "sign": hashlib.md5(cadena.encode("utf-8")).hexdigest(),
    }
    return procesar_confirmacion_payu(datos, configuracion=configuracion)
