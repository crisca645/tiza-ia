from dataclasses import dataclass, field
from ipaddress import ip_address
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


@dataclass(frozen=True)
class ConfiguracionPayU:
    environment: str
    merchant_id: str
    account_id: str
    api_key: str = field(repr=False)
    confirmation_secret: str = field(repr=False)
    response_url: str
    confirmation_url: str
    production_url: str

    @property
    def response_url_local(self) -> bool:
        try:
            host = urlparse(self.response_url).hostname
        except ValueError:
            return False
        if host is None:
            return False

        host = host.rstrip(".").lower()
        if host == "localhost" or host.endswith((".localhost", ".local")):
            return True

        try:
            direccion = ip_address(host)
        except ValueError:
            return False
        return (
            direccion.is_private
            or direccion.is_loopback
            or direccion.is_link_local
        )


def obtener_configuracion_payu(operacion: str) -> ConfiguracionPayU:
    ambiente = settings.PAYU_ENV
    if ambiente not in {"sandbox", "production"}:
        raise ImproperlyConfigured("PAYU_ENV debe ser sandbox o production.")

    url_produccion = urlparse(settings.PAYU_PRODUCTION_URL)
    if ambiente == "production" and (
        not settings.PAYU_PRODUCTION_URL
        or url_produccion.scheme != "https"
        or not url_produccion.netloc
    ):
        raise ImproperlyConfigured(
            "PAYU_PRODUCTION_URL debe ser una URL HTTPS explícita y verificada."
        )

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
            "PAYU_API_KEY",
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
        confirmation_secret=(
            settings.PAYU_CONFIRMATION_SECRET.strip()
            or settings.PAYU_API_KEY.strip()
        ),
        response_url=settings.PAYU_RESPONSE_URL,
        confirmation_url=settings.PAYU_CONFIRMATION_URL,
        production_url=settings.PAYU_PRODUCTION_URL,
    )
