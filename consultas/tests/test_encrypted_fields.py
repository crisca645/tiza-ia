from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import Conversation, ExternalIdentity, Message
from consultas.services.encryption import EncryptionConfigurationError
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


class PruebasCamposCifrados(CryptoTestSettingsMixin, TestCase):
    def crear_propietario(self, nombre="propietario-cifrado-sintetico"):
        return get_user_model().objects.create_user(
            username=nombre
        )

    def test_campos_sensibles_se_guardan_cifrados_y_se_recuperan_por_orm(self):
        propietario = self.crear_propietario()
        identidad = ExternalIdentity.objects.create(
            user=propietario,
            issuer="https://auth0.test.local/",
            subject="auth0|perfil-cifrado",
            name="Nombre centinela sensible",
            institution="Institución centinela sensible",
        )
        conversacion = Conversation.objects.create(
            owner=propietario,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        mensaje = Message.objects.create(
            conversation=conversacion,
            sequence=1,
            role=Message.Role.USER,
            content="Consulta centinela sensible",
        )

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, institution FROM consultas_externalidentity "
                "WHERE id = %s",
                [identidad.pk],
            )
            nombre_guardado, institucion_guardada = cursor.fetchone()
            cursor.execute(
                "SELECT content FROM consultas_message WHERE id = %s",
                [mensaje.pk],
            )
            contenido_guardado = cursor.fetchone()[0]

        for valor_guardado in (
            nombre_guardado,
            institucion_guardada,
            contenido_guardado,
        ):
            with self.subTest(valor_guardado=valor_guardado[:12]):
                self.assertTrue(valor_guardado.startswith("enc:v1:"))
        self.assertNotIn("Nombre centinela sensible", nombre_guardado)
        self.assertNotIn("Institución centinela sensible", institucion_guardada)
        self.assertNotIn("Consulta centinela sensible", contenido_guardado)

        identidad_recuperada = ExternalIdentity.objects.get(pk=identidad.pk)
        mensaje_recuperado = Message.objects.get(pk=mensaje.pk)
        self.assertEqual(identidad_recuperada.name, "Nombre centinela sensible")
        self.assertEqual(
            identidad_recuperada.institution,
            "Institución centinela sensible",
        )
        self.assertEqual(mensaje_recuperado.content, "Consulta centinela sensible")

    def test_no_guarda_texto_claro_si_falta_la_clave(self):
        propietario = self.crear_propietario()
        conversacion = Conversation.objects.create(
            owner=propietario,
            expires_at=timezone.now() + timedelta(hours=1),
        )

        with override_settings(ENCRYPTION_KEY="", ENCRYPTION_OLD_KEYS=()):
            with self.assertRaises(EncryptionConfigurationError):
                with transaction.atomic():
                    Message.objects.create(
                        conversation=conversacion,
                        sequence=1,
                        role=Message.Role.USER,
                        content="No guardar esta consulta en claro",
                    )

        self.assertFalse(Message.objects.filter(conversation=conversacion).exists())

    def test_perfil_limita_el_texto_claro_a_doscientos_caracteres(self):
        for campo in ("name", "institution"):
            with self.subTest(campo=campo):
                valores = {
                    "user": self.crear_propietario(f"propietario-{campo}"),
                    "issuer": "https://auth0.test.local/",
                    "subject": f"auth0|perfil-largo-{campo}",
                    "name": "Nombre válido",
                    "institution": "Institución válida",
                    campo: "X" * 201,
                }
                identidad = ExternalIdentity(**valores)

                with self.assertRaises(ValidationError) as error:
                    identidad.full_clean()

                self.assertIn(campo, error.exception.message_dict)
