from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from consultas.services.payu_config import obtener_configuracion_payu
from consultas.tests.crypto_test_settings import nueva_clave_sintetica


@override_settings(
    SECRET_KEY="django-payu-configuracion-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-payu.test",
    AUTH0_CLIENT_ID="auth0-id-payu-sintetico",
    AUTH0_CLIENT_SECRET="auth0-clave-payu-sintetica",
    GEMINI_API_KEY="gemini-payu-sintetica",
    GEMINI_MODEL="gemini-payu-pruebas",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    ENCRYPTION_KEY=nueva_clave_sintetica(),
    ENCRYPTION_OLD_KEYS=(),
    PAYU_ENVIRONMENT="sandbox",
    PAYU_MERCHANT_ID="999888777666",
    PAYU_ACCOUNT_ID="666777",
    PAYU_API_KEY="api-key-payu-sintetica",
    PAYU_CONFIRMATION_HMAC_KEY="hmac-payu-sintetica",
    PAYU_RESPONSE_URL="https://tiza.test/pagos/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza.test/pagos/confirmacion/",
)
class PruebasConfiguracionPayU(SimpleTestCase):
    def test_lee_configuracion_sandbox_fijada_por_la_prueba(self):
        configuracion = obtener_configuracion_payu("checkout")

        self.assertEqual(configuracion.environment, "sandbox")
        self.assertEqual(configuracion.merchant_id, "999888777666")
        self.assertEqual(configuracion.account_id, "666777")
        self.assertEqual(configuracion.api_key, "api-key-payu-sintetica")
        self.assertEqual(
            configuracion.response_url,
            "https://tiza.test/pagos/retorno/",
        )

    @override_settings(PAYU_ENVIRONMENT="produccion")
    def test_rechaza_un_entorno_no_reconocido(self):
        with self.assertRaises(ImproperlyConfigured):
            obtener_configuracion_payu("checkout")

    @override_settings(PAYU_MERCHANT_ID="")
    def test_rechaza_datos_de_checkout_incompletos(self):
        with self.assertRaisesMessage(
            ImproperlyConfigured,
            "Configuración PayU incompleta.",
        ):
            obtener_configuracion_payu("checkout")

    @override_settings(PAYU_CONFIRMATION_HMAC_KEY="")
    def test_rechaza_confirmacion_sin_secreto_hmac(self):
        with self.assertRaisesMessage(
            ImproperlyConfigured,
            "Configuración PayU incompleta.",
        ):
            obtener_configuracion_payu("confirmacion")

    def test_rechaza_una_operacion_no_reconocida(self):
        with self.assertRaises(ImproperlyConfigured):
            obtener_configuracion_payu("desconocida")
