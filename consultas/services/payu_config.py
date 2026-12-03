from dataclasses import dataclass, field

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


@dataclass(frozen=True)
class ConfiguracionPayU:
    environment: str
    merchant_id: str
    account_id: str
    api_key: str = field(repr=False)
    confirmation_hmac_key: str = field(repr=False)
    response_url: str
    confirmation_url: str


def obtener_configuracion_payu(operacion: str) -> ConfiguracionPayU:
    ambiente = settings.PAYU_ENVIRONMENT
    if ambiente not in {"sandbox", "production"}:
        raise ImproperlyConfigured("PAYU_ENVIRONMENT debe ser sandbox o production.")

    requisitos = {
        "checkout": (
            "PAYU_MERCHANT_ID",
            "PAYU_ACCOUNT_ID",
            "PAYU_API_KEY",
            "PAYU_RESPONSE_URL",
            "PAYU_CONFIRMATION_URL",
        ),
        "confirmacion": (
            "PAYU_MERCHANT_ID",
            "PAYU_CONFIRMATION_HMAC_KEY",
        ),
    }
    if operacion not in requisitos:
        raise ImproperlyConfigured("Operación PayU no reconocida.")

    faltantes = [
        nombre
        for nombre in requisitos[operacion]
        if not getattr(settings, nombre, "").strip()
    ]
    if faltantes:
        raise ImproperlyConfigured("Configuración PayU incompleta.")

    return ConfiguracionPayU(
        environment=ambiente,
        merchant_id=settings.PAYU_MERCHANT_ID,
        account_id=settings.PAYU_ACCOUNT_ID,
        api_key=settings.PAYU_API_KEY,
        confirmation_hmac_key=settings.PAYU_CONFIRMATION_HMAC_KEY,
        response_url=settings.PAYU_RESPONSE_URL,
        confirmation_url=settings.PAYU_CONFIRMATION_URL,
    )
