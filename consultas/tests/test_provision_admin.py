from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from consultas.models import ExternalIdentity
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-provision-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    AUTH0_DOMAIN="auth0-provision.test",
    AUTH0_CLIENT_ID="cliente-provision-sintetico",
    AUTH0_CLIENT_SECRET="secreto-provision-sintetico",
    GEMINI_API_KEY="gemini-provision-sintetico",
    GEMINI_MODEL="gemini-provision-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=60,
)
class PruebasProvisionAdministrador(CryptoTestSettingsMixin, TestCase):
    def crear_identidad(self, subject):
        usuario = get_user_model().objects.create_user(
            username=f"usuario-{subject.replace('|', '-')}",
        )
        usuario.set_unusable_password()
        usuario.save(update_fields=["password"])
        usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        identidad = ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://auth0-provision.test/",
            subject=subject,
            name="Usuario sintético",
            institution="Institución de prueba",
        )
        return usuario, identidad

    def test_comando_promueve_identidad_vinculada_sin_crear_superusuario(self):
        usuario, identidad = self.crear_identidad("auth0|promovido")

        call_command(
            "provision_auth0_admin",
            subject=identidad.subject,
            stdout=StringIO(),
        )

        usuario.refresh_from_db()
        self.assertTrue(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertFalse(usuario.has_usable_password())
        self.assertTrue(usuario.groups.filter(name="administrador").exists())
        self.assertFalse(usuario.groups.filter(name="usuario_suscriptor").exists())

    def test_comando_rechaza_subject_sin_identidad_vinculada(self):
        salida = StringIO()

        with self.assertRaises(CommandError):
            call_command(
                "provision_auth0_admin",
                subject="auth0|inexistente",
                stdout=salida,
            )

        self.assertEqual(get_user_model().objects.count(), 0)

    def test_comando_es_idempotente_para_una_identidad_administradora(self):
        usuario, identidad = self.crear_identidad("auth0|idempotente")

        call_command(
            "provision_auth0_admin",
            subject=identidad.subject,
            stdout=StringIO(),
        )
        call_command(
            "provision_auth0_admin",
            subject=identidad.subject,
            stdout=StringIO(),
        )

        usuario.refresh_from_db()
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(usuario.groups.filter(name="administrador").count(), 1)
