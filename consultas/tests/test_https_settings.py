import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase, override_settings

from consultas.tests.crypto_test_settings import (
    CryptoTestSettingsMixin,
    nueva_clave_sintetica,
)


class PruebasConfiguracionHTTPS(CryptoTestSettingsMixin, SimpleTestCase):
    def evaluar_settings(self, debug, https):
        entorno = {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "PYTHON_DOTENV_DISABLED": "1",
            "DJANGO_SECRET_KEY": "django-https-sintetico",
            "DJANGO_DEBUG": "true" if debug else "false",
            "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
            "AUTH0_DOMAIN": "auth0-https.example.test",
            "AUTH0_CLIENT_ID": "auth0-https-id-sintetico",
            "AUTH0_CLIENT_SECRET": "auth0-https-secreto-sintetico",
            "GEMINI_API_KEY": "gemini-https-sintetico",
            "GEMINI_MODEL": "modelo-https-sintetico",
            "GEMINI_TIMEOUT_SECONDS": "5",
            "CONVERSATION_TTL_MINUTES": "20",
            "ENCRYPTION_KEY": nueva_clave_sintetica(),
            "ENCRYPTION_OLD_KEYS": "",
            "DJANGO_HTTPS_ENABLED": "true" if https else "false",
        }
        for nombre in ("PATH", "SystemRoot", "WINDIR", "TEMP", "TMP"):
            if nombre in os.environ:
                entorno[nombre] = os.environ[nombre]

        codigo = """
import json
from django.conf import settings

print(json.dumps({
    "debug": settings.DEBUG,
    "https": settings.DJANGO_HTTPS_ENABLED,
    "redirect": settings.SECURE_SSL_REDIRECT,
    "hsts": settings.SECURE_HSTS_SECONDS,
    "hsts_subdomains": settings.SECURE_HSTS_INCLUDE_SUBDOMAINS,
    "hsts_preload": settings.SECURE_HSTS_PRELOAD,
    "session_cookie": settings.SESSION_COOKIE_SECURE,
    "csrf_cookie": settings.CSRF_COOKIE_SECURE,
}))
"""
        return subprocess.run(
            [sys.executable, "-c", codigo],
            check=False,
            capture_output=True,
            cwd=Path(__file__).resolve().parents[2],
            env=entorno,
            text=True,
            timeout=15,
        )

    @override_settings(DEBUG=True, DJANGO_HTTPS_ENABLED=False)
    def test_desarrollo_local_conserva_http_sin_redireccion_ni_cookies_seguras(self):
        resultado = self.evaluar_settings(debug=True, https=False)

        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        configuracion = json.loads(resultado.stdout)
        self.assertTrue(configuracion["debug"])
        self.assertFalse(configuracion["https"])
        self.assertFalse(configuracion["redirect"])
        self.assertEqual(configuracion["hsts"], 0)
        self.assertFalse(configuracion["session_cookie"])
        self.assertFalse(configuracion["csrf_cookie"])

    @override_settings(DEBUG=False, DJANGO_HTTPS_ENABLED=True)
    def test_produccion_activa_redireccion_hsts_y_cookies_seguras(self):
        resultado = self.evaluar_settings(debug=False, https=True)

        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        configuracion = json.loads(resultado.stdout)
        self.assertTrue(configuracion["redirect"])
        self.assertEqual(configuracion["hsts"], 31536000)
        self.assertFalse(configuracion["hsts_subdomains"])
        self.assertFalse(configuracion["hsts_preload"])
        self.assertTrue(configuracion["session_cookie"])
        self.assertTrue(configuracion["csrf_cookie"])

    @override_settings(DEBUG=False, DJANGO_HTTPS_ENABLED=False)
    def test_produccion_falla_si_https_no_esta_habilitado(self):
        resultado = self.evaluar_settings(debug=False, https=False)

        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("DJANGO_HTTPS_ENABLED", resultado.stderr)
