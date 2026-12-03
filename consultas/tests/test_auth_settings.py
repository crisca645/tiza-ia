import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase, override_settings

from consultas.services.auth0 import Auth0OIDCService
from consultas.tests.crypto_test_settings import nueva_clave_sintetica


@override_settings(
    AUTH0_DOMAIN="auth0.test.local",
    AUTH0_CLIENT_ID="client-id-sintetico",
    AUTH0_CLIENT_SECRET="secreto-sintetico",
    DEBUG=True,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    ENCRYPTION_KEY=nueva_clave_sintetica(),
    ENCRYPTION_OLD_KEYS=(),
    DJANGO_HTTPS_ENABLED=False,
)
class PruebasConfiguracionAutenticacion(SimpleTestCase):
    @patch("consultas.services.auth0.OAuth")
    def test_solicita_el_alcance_email_al_proveedor_oidc(self, oauth):
        Auth0OIDCService()

        argumentos = oauth.return_value.register.call_args.kwargs
        self.assertEqual(
            argumentos["client_kwargs"]["scope"],
            "openid profile email",
        )

    def test_lee_configuracion_auth0_del_entorno_sintetico(self):
        entorno = os.environ.copy()
        entorno.update(
            {
                "PYTHON_DOTENV_DISABLED": "1",
                "DJANGO_SETTINGS_MODULE": "config.settings",
                "DJANGO_SECRET_KEY": "clave-django-sintetica",
                "DJANGO_DEBUG": "False",
                "DJANGO_ALLOWED_HOSTS": "testserver,localhost",
                "AUTH0_DOMAIN": "auth0-config.test.local",
                "AUTH0_CLIENT_ID": "id-configuracion-sintetico",
                "AUTH0_CLIENT_SECRET": "secreto-configuracion-sintetico",
                "GEMINI_API_KEY": "gemini-configuracion-sintetica",
                "GEMINI_MODEL": "modelo-configuracion-sintetico",
                "GEMINI_TIMEOUT_SECONDS": "7",
                "CONVERSATION_TTL_MINUTES": "13",
                "ENCRYPTION_KEY": nueva_clave_sintetica(),
                "ENCRYPTION_OLD_KEYS": "",
                "DJANGO_HTTPS_ENABLED": "true",
            }
        )
        codigo = """
from django.conf import settings

esperado = (
    "auth0-config.test.local",
    "id-configuracion-sintetico",
    "secreto-configuracion-sintetico",
)
actual = (
    settings.AUTH0_DOMAIN,
    settings.AUTH0_CLIENT_ID,
    settings.AUTH0_CLIENT_SECRET,
)
print("OK" if actual == esperado else "FAIL")
"""
        resultado = subprocess.run(
            [sys.executable, "-c", codigo],
            cwd=Path(__file__).resolve().parents[2],
            env=entorno,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

        self.assertEqual(resultado.returncode, 0)
        self.assertEqual(resultado.stdout.strip(), "OK")

    def test_habilita_aplicaciones_y_middleware_de_autenticacion(self):
        self.assertIn("django.contrib.auth", settings.INSTALLED_APPS)
        self.assertIn("django.contrib.admin", settings.INSTALLED_APPS)
        self.assertIn("django.contrib.messages", settings.INSTALLED_APPS)
        self.assertIn(
            "django.contrib.auth.middleware.AuthenticationMiddleware",
            settings.MIDDLEWARE,
        )
        self.assertIn(
            "django.contrib.messages.middleware.MessageMiddleware",
            settings.MIDDLEWARE,
        )

    def test_configura_cookies_de_sesion_y_csrf(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, "Lax")
