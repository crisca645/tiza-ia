import base64
import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase, override_settings


def _clave_sintetica():
    return base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")


class EncryptionSettingsTests(SimpleTestCase):
    @override_settings(
        DJANGO_SECRET_KEY="django-synthetic",
        GEMINI_API_KEY="gemini-synthetic",
        AUTH0_DOMAIN="auth0.example.test",
        AUTH0_CLIENT_ID="client-synthetic",
        AUTH0_CLIENT_SECRET="auth0-secret-synthetic",
    )
    def test_lee_configuracion_criptografica_desde_entorno_aislado(self):
        clave_activa = _clave_sintetica()
        claves_anteriores = [_clave_sintetica(), _clave_sintetica()]
        entorno = {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "PYTHON_DOTENV_DISABLED": "1",
            "DJANGO_SECRET_KEY": "django-synthetic",
            "DJANGO_DEBUG": "True",
            "DJANGO_HTTPS_ENABLED": "false",
            "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1,testserver",
            "AUTH0_DOMAIN": "auth0.example.test",
            "AUTH0_CLIENT_ID": "client-synthetic",
            "AUTH0_CLIENT_SECRET": "auth0-secret-synthetic",
            "GEMINI_API_KEY": "gemini-synthetic",
            "GEMINI_MODEL": "test-model",
            "GEMINI_TIMEOUT_SECONDS": "3",
            "CONVERSATION_TTL_MINUTES": "10",
            "ENCRYPTION_KEY": clave_activa,
            "ENCRYPTION_OLD_KEYS": ",".join(claves_anteriores),
        }
        for nombre in ("PATH", "SystemRoot", "WINDIR", "TEMP", "TMP"):
            if nombre in os.environ:
                entorno[nombre] = os.environ[nombre]

        codigo = """
import json
import os
from django.conf import settings

assert settings.ENCRYPTION_KEY == os.environ["ENCRYPTION_KEY"]
assert list(settings.ENCRYPTION_OLD_KEYS) == os.environ["ENCRYPTION_OLD_KEYS"].split(",")
assert settings.DJANGO_HTTPS_ENABLED is False
print(json.dumps({"configuracion": "correcta"}))
"""
        raiz = Path(__file__).resolve().parents[2]
        resultado = subprocess.run(
            [sys.executable, "-c", codigo],
            check=True,
            capture_output=True,
            cwd=raiz,
            env=entorno,
            text=True,
        )

        self.assertEqual(
            json.loads(resultado.stdout),
            {"configuracion": "correcta"},
        )
