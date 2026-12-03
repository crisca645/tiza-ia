import os
import subprocess
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from consultas.services.payu_config import obtener_configuracion_payu
from consultas.tests.crypto_test_settings import nueva_clave_sintetica


def _entorno_django_sintetico(**variables):
    entorno = {
        "PYTHON_DOTENV_DISABLED": "1",
        "DJANGO_SETTINGS_MODULE": "config.settings",
        "DJANGO_SECRET_KEY": "django-subprocess-sintetico",
        "DJANGO_DEBUG": "true",
        "DJANGO_ALLOWED_HOSTS": "testserver",
        "DJANGO_HTTPS_ENABLED": "false",
        "AUTH0_DOMAIN": "auth0-config.synthetic.test",
        "AUTH0_CLIENT_ID": "auth0-config-id-sintetico",
        "AUTH0_CLIENT_SECRET": "auth0-config-secret-sintetico",
        "GEMINI_API_KEY": "gemini-config-sintetica",
        "GEMINI_MODEL": "gemini-config-prueba",
        "GEMINI_TIMEOUT_SECONDS": "7",
        "CONVERSATION_TTL_MINUTES": "23",
        "ENCRYPTION_KEY": nueva_clave_sintetica(),
        "ENCRYPTION_OLD_KEYS": "",
        "PAYU_MERCHANT_ID": "999888777666",
        "PAYU_ACCOUNT_ID": "666777",
        "PAYU_API_KEY": "api-key-config-sintetica",
        "PAYU_RESPONSE_URL": "https://tiza-config.synthetic.test/retorno/",
        "PAYU_CONFIRMATION_URL": "https://tiza-config.synthetic.test/confirmacion/",
        "PAYU_PRODUCTION_URL": "",
    }
    for nombre in ("PATH", "SystemRoot", "WINDIR", "TEMP", "TMP"):
        if nombre in os.environ:
            entorno[nombre] = os.environ[nombre]
    for nombre, valor in variables.items():
        if valor is None:
            entorno.pop(nombre, None)
        else:
            entorno[nombre] = valor
    return entorno


def _importar_settings(**variables):
    codigo = """
from django.conf import settings
print(settings.PAYU_ENV)
print(settings.PAYU_CONFIRMATION_SECRET)
"""
    return subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=Path(__file__).resolve().parents[2],
        env=_entorno_django_sintetico(**variables),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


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
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="999888777666",
    PAYU_ACCOUNT_ID="666777",
    PAYU_API_KEY="api-key-payu-sintetica",
    PAYU_CONFIRMATION_SECRET="hmac-payu-sintetico",
    PAYU_RESPONSE_URL="https://tiza.test/pagos/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza.test/pagos/confirmacion/",
    PAYU_PRODUCTION_URL="",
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

    def test_detecta_respuesta_local_o_privada_y_conserva_url_publica(self):
        for url in (
            "http://localhost:8000/suscripciones/pagos/retorno/",
            "http://127.0.0.1:8000/suscripciones/pagos/retorno/",
            "http://192.168.1.25:8000/suscripciones/pagos/retorno/",
            "http://[fd00::1]:8000/suscripciones/pagos/retorno/",
        ):
            with self.subTest(url=url), override_settings(PAYU_RESPONSE_URL=url):
                configuracion = obtener_configuracion_payu("checkout")
                self.assertTrue(configuracion.response_url_local)

        with override_settings(
            PAYU_RESPONSE_URL="https://tiza-publica.synthetic.test/retorno/"
        ):
            configuracion = obtener_configuracion_payu("checkout")
            self.assertFalse(configuracion.response_url_local)

    def test_prefiere_secreto_de_confirmacion_explicito(self):
        configuracion = obtener_configuracion_payu("confirmacion")

        self.assertEqual(
            configuracion.confirmation_secret,
            "hmac-payu-sintetico",
        )

    @override_settings(PAYU_CONFIRMATION_SECRET="")
    def test_usa_api_key_como_secreto_de_confirmacion_si_no_hay_secreto_aparte(self):
        configuracion = obtener_configuracion_payu("confirmacion")

        self.assertEqual(
            configuracion.confirmation_secret,
            "api-key-payu-sintetica",
        )

    @override_settings(PAYU_ENV="produccion")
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

    @override_settings(PAYU_CONFIRMATION_SECRET="", PAYU_API_KEY="")
    def test_rechaza_confirmacion_sin_secreto_ni_api_key(self):
        with self.assertRaisesMessage(
            ImproperlyConfigured,
            "Configuración PayU incompleta.",
        ):
            obtener_configuracion_payu("confirmacion")

    def test_rechaza_una_operacion_no_reconocida(self):
        with self.assertRaises(ImproperlyConfigured):
            obtener_configuracion_payu("desconocida")

    def test_entorno_sandbox_y_secreto_fallback_se_lee_del_entorno_propio(self):
        resultado = _importar_settings(PAYU_ENV=None, PAYU_CONFIRMATION_SECRET=None)

        self.assertEqual(resultado.returncode, 0)
        self.assertEqual(
            resultado.stdout.splitlines(),
            ["sandbox", "api-key-config-sintetica"],
        )

    def test_produccion_no_arranca_sin_url_explicita(self):
        resultado = _importar_settings(
            PAYU_ENV="production",
            PAYU_PRODUCTION_URL="",
        )

        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("PAYU_PRODUCTION_URL", resultado.stderr)

    def test_produccion_acepta_url_https_explicita(self):
        resultado = _importar_settings(
            PAYU_ENV="production",
            PAYU_PRODUCTION_URL="https://payu-production.synthetic.test/checkout",
        )

        self.assertEqual(resultado.returncode, 0)
        self.assertEqual(resultado.stdout.splitlines()[0], "production")

    def test_produccion_rechaza_url_no_segura(self):
        resultado = _importar_settings(
            PAYU_ENV="production",
            PAYU_PRODUCTION_URL="http://payu-production.synthetic.test/checkout",
        )

        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("PAYU_PRODUCTION_URL", resultado.stderr)
