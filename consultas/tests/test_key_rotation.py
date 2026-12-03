from io import StringIO

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import Conversation, ExternalIdentity, Message
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


def clave_sintetica():
    return Fernet.generate_key().decode("ascii")


class PruebasRotacionClaves(CryptoTestSettingsMixin, TestCase):
    def crear_datos_cifrados(self, clave):
        with override_settings(ENCRYPTION_KEY=clave, ENCRYPTION_OLD_KEYS=()):
            usuario = get_user_model().objects.create_user(
                username="usuario-rotacion-sintetico",
            )
            identidad = ExternalIdentity.objects.create(
                user=usuario,
                issuer="https://auth0.test.local/",
                subject="auth0|rotacion-sintetica",
                name="Nombre centinela de rotación",
                institution="Institución centinela de rotación",
            )
            conversacion = Conversation.objects.create(
                owner=usuario,
                expires_at=timezone.now(),
            )
            mensaje = Message.objects.create(
                conversation=conversacion,
                sequence=1,
                role=Message.Role.USER,
                content="Consulta centinela de rotación",
            )
        return identidad, mensaje

    def valores_almacenados(self, identidad, mensaje):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, institution FROM consultas_externalidentity "
                "WHERE id = %s",
                [identidad.pk],
            )
            datos_identidad = cursor.fetchone()
            cursor.execute(
                "SELECT content FROM consultas_message WHERE id = %s",
                [mensaje.pk],
            )
            contenido = cursor.fetchone()[0]
        return (*datos_identidad, contenido)

    def test_comando_reescribe_con_clave_activa_sin_emitir_datos(self):
        clave_anterior = clave_sintetica()
        clave_activa = clave_sintetica()
        identidad, mensaje = self.crear_datos_cifrados(clave_anterior)
        valores_anteriores = self.valores_almacenados(identidad, mensaje)
        salida = StringIO()

        with override_settings(
            ENCRYPTION_KEY=clave_activa,
            ENCRYPTION_OLD_KEYS=(clave_anterior,),
        ):
            call_command("rotate_encryption_keys", stdout=salida)
            identidad.refresh_from_db()
            mensaje.refresh_from_db()

            self.assertEqual(identidad.name, "Nombre centinela de rotación")
            self.assertEqual(
                identidad.institution,
                "Institución centinela de rotación",
            )
            self.assertEqual(mensaje.content, "Consulta centinela de rotación")

        valores_nuevos = self.valores_almacenados(identidad, mensaje)
        self.assertNotEqual(valores_anteriores, valores_nuevos)
        self.assertTrue(all(valor.startswith("enc:v1:") for valor in valores_nuevos))
        self.assertNotIn("centinela", salida.getvalue())
        self.assertNotIn(clave_anterior, salida.getvalue())
        self.assertNotIn(clave_activa, salida.getvalue())

    def test_comando_sin_clave_falla_sin_alterar_registros(self):
        clave_anterior = clave_sintetica()
        identidad, mensaje = self.crear_datos_cifrados(clave_anterior)
        valores_antes = self.valores_almacenados(identidad, mensaje)

        with override_settings(ENCRYPTION_KEY="", ENCRYPTION_OLD_KEYS=()):
            with self.assertRaises(CommandError):
                call_command("rotate_encryption_keys", stdout=StringIO())

        self.assertEqual(
            self.valores_almacenados(identidad, mensaje),
            valores_antes,
        )
