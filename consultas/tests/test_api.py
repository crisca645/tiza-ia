import json
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from consultas.models import Conversation, ExternalIdentity, Message
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin
from consultas.tests.fakes import FakeAIService


class PruebasAPIConsultas(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.cliente = Client()
        self.usuario = get_user_model().objects.create_user(
            username="usuario-prueba"
        )
        self.usuario.set_unusable_password()
        self.usuario.save(update_fields=["password"])
        self.usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        ExternalIdentity.objects.create(
            user=self.usuario,
            issuer="https://auth0.test.local/",
            subject="auth0|usuario-prueba",
            name="Usuario de prueba",
            institution="Institución sintética",
        )
        self.cliente.force_login(self.usuario)

    def enviar(self, datos, cliente=None):
        return (cliente or self.cliente).post(
            "/api/consultas/",
            data=json.dumps(datos),
            content_type="application/json",
        )

    def crear_conversacion(self, propietario):
        return Conversation.objects.create(
            owner=propietario,
            expires_at=timezone.now() + timedelta(hours=1),
        )

    def test_consulta_exitosa_crea_conversacion_y_persiste_el_turno(self):
        servicio = FakeAIService(response="Respuesta jurídica sintética")

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar({"consulta": "Consulta educativa sintética"})

        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        conversacion = Conversation.objects.get(pk=datos["conversation_id"])
        mensajes = list(
            Message.objects.filter(conversation=conversacion).order_by("sequence")
        )
        self.assertEqual(datos["respuesta"], "Respuesta jurídica sintética")
        self.assertEqual(conversacion.owner_id, self.usuario.pk)
        self.assertEqual(
            [(mensaje.role, mensaje.content) for mensaje in mensajes],
            [
                ("user", "Consulta educativa sintética"),
                ("assistant", "Respuesta jurídica sintética"),
            ],
        )
        self.assertEqual(
            servicio.calls,
            [[{"role": "user", "content": "Consulta educativa sintética"}]],
        )

    @override_settings(CONVERSATION_TTL_MINUTES=60)
    def test_seguimiento_conserva_contexto_y_renueva_expiracion(self):
        servicio = FakeAIService(response="Respuesta sintética")

        with patch("consultas.views.get_ai_service", return_value=servicio):
            primera_respuesta = self.enviar({"consulta": "Consulta inicial sintética"})
            identificador = primera_respuesta.json()["conversation_id"]
            conversacion = Conversation.objects.get(pk=identificador)
            expiracion_anterior = timezone.now() + timedelta(minutes=5)
            Conversation.objects.filter(pk=identificador).update(
                expires_at=expiracion_anterior
            )

            segunda_respuesta = self.enviar(
                {
                    "conversation_id": identificador,
                    "consulta": "Pregunta de seguimiento sintética",
                }
            )

        self.assertEqual(segunda_respuesta.status_code, 200)
        conversacion.refresh_from_db()
        self.assertGreater(conversacion.expires_at, expiracion_anterior)
        self.assertEqual(
            servicio.calls[1],
            [
                {"role": "user", "content": "Consulta inicial sintética"},
                {"role": "assistant", "content": "Respuesta sintética"},
                {"role": "user", "content": "Pregunta de seguimiento sintética"},
            ],
        )

    def test_consulta_vacia_no_invoca_el_servicio_ni_persiste(self):
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar({"consulta": "   "})

        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(servicio.calls, [])
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)

    def test_rechaza_conversacion_de_otro_usuario(self):
        otro_usuario = get_user_model().objects.create_user(
            username="otro-propietario"
        )
        conversacion = self.crear_conversacion(otro_usuario)
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar(
                {
                    "conversation_id": str(conversacion.id),
                    "consulta": "Pregunta sintética",
                }
            )

        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(servicio.calls, [])

    def test_rechaza_identificador_de_conversacion_inexistente(self):
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar(
                {
                    "conversation_id": str(uuid.uuid4()),
                    "consulta": "Pregunta sintética",
                }
            )

        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(servicio.calls, [])

    def test_error_del_proveedor_no_persiste_el_turno(self):
        servicio = FakeAIService(error=RuntimeError("error sintético"))

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar({"consulta": "Consulta sintética"})

        self.assertEqual(respuesta.status_code, 502)
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)

    def test_timeout_del_proveedor_no_persiste_el_turno(self):
        servicio = FakeAIService(timeout=True)

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar({"consulta": "Consulta sintética"})

        self.assertEqual(respuesta.status_code, 504)
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)

    def test_rechaza_solicitud_sin_token_csrf(self):
        cliente_con_csrf = Client(enforce_csrf_checks=True)
        respuesta = self.enviar(
            {"consulta": "Consulta sintética"},
            cliente=cliente_con_csrf,
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["error"], "csrf_invalido")
