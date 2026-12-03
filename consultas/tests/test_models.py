import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from consultas.models import Conversation, Message
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


class PruebasConversation(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.usuario = get_user_model().objects.create_user(
            username="usuario-modelo-sintetico"
        )
        self.usuario.set_unusable_password()
        self.usuario.save(update_fields=["password"])

    def crear_conversacion(self):
        return Conversation.objects.create(
            owner=self.usuario,
            expires_at=timezone.now() + timedelta(hours=1),
        )

    def test_id_es_uuid_y_las_fechas_se_inicializan(self):
        conversacion = self.crear_conversacion()

        self.assertIsInstance(conversacion.id, uuid.UUID)
        self.assertIsNotNone(conversacion.created_at)
        self.assertIsNotNone(conversacion.updated_at)
        self.assertTrue(timezone.is_aware(conversacion.created_at))
        self.assertTrue(timezone.is_aware(conversacion.updated_at))
        self.assertGreater(conversacion.expires_at, timezone.now())

    def test_propietario_es_obligatorio_en_conversaciones_nuevas(self):
        conversacion = Conversation(
            expires_at=timezone.now() + timedelta(hours=1),
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Toda conversación nueva debe tener una persona propietaria.",
        ):
            conversacion.save()

    def test_mensaje_acepta_roles_validos_y_se_relaciona_con_conversacion(self):
        conversacion = self.crear_conversacion()

        for secuencia, rol in enumerate(("user", "assistant"), start=1):
            with self.subTest(rol=rol):
                mensaje = Message.objects.create(
                    conversation=conversacion,
                    sequence=secuencia,
                    role=rol,
                    content=f"Contenido {secuencia}",
                )

                self.assertEqual(mensaje.conversation, conversacion)
                self.assertEqual(mensaje.role, rol)
                self.assertIsNotNone(mensaje.created_at)

    def test_mensaje_rechaza_contenido_vacio_y_rol_no_permitido(self):
        conversacion = self.crear_conversacion()
        mensaje_vacio = Message(
            conversation=conversacion,
            sequence=1,
            role="user",
            content="",
        )
        mensaje_con_rol_invalido = Message(
            conversation=conversacion,
            sequence=1,
            role="system",
            content="Contenido sintético",
        )

        with self.assertRaises(ValidationError):
            mensaje_vacio.full_clean()

        with self.assertRaises(ValidationError):
            mensaje_con_rol_invalido.full_clean()

    def test_secuencia_es_positiva_unica_por_conversacion_y_ordenable(self):
        conversacion = self.crear_conversacion()
        otro_usuario = get_user_model().objects.create_user(
            username="otro-usuario-modelo-sintetico"
        )
        otra_conversacion = Conversation.objects.create(
            owner=otro_usuario,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        Message.objects.create(
            conversation=conversacion,
            sequence=2,
            role="assistant",
            content="Respuesta sintética",
        )
        Message.objects.create(
            conversation=conversacion,
            sequence=1,
            role="user",
            content="Consulta sintética",
        )
        mismo_numero_en_otra_conversacion = Message(
            conversation=otra_conversacion,
            sequence=1,
            role="user",
            content="Otra consulta sintética",
        )
        secuencia_duplicada = Message(
            conversation=conversacion,
            sequence=1,
            role="assistant",
            content="Otra respuesta sintética",
        )
        secuencia_no_positiva = Message(
            conversation=conversacion,
            sequence=0,
            role="user",
            content="Consulta sintética",
        )

        mismo_numero_en_otra_conversacion.full_clean()
        with self.assertRaises(ValidationError):
            secuencia_duplicada.full_clean()
        with self.assertRaises(ValidationError):
            secuencia_no_positiva.full_clean()

        contenidos = list(
            Message.objects.filter(conversation=conversacion)
            .order_by("sequence")
            .values_list("content", flat=True)
        )
        self.assertEqual(
            contenidos,
            ["Consulta sintética", "Respuesta sintética"],
        )
