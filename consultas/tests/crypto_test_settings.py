from cryptography.fernet import Fernet
from django.test import override_settings


def nueva_clave_sintetica():
    return Fernet.generate_key().decode("ascii")


class CryptoTestSettingsMixin:
    def setUp(self):
        ajustes = override_settings(
            ENCRYPTION_KEY=nueva_clave_sintetica(),
            ENCRYPTION_OLD_KEYS=(),
            DJANGO_HTTPS_ENABLED=False,
        )
        ajustes.enable()
        self.addCleanup(ajustes.disable)
        super().setUp()
