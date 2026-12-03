import json
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from consultas.models import (
    Conversation,
    ExternalIdentity,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin
from consultas.tests.fakes import FakeAIService


@override_settings(
    SECRET_KEY="django-propiedad-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver", "localhost"],
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    AUTH0_DOMAIN="auth0-propiedad.test",
    AUTH0_CLIENT_ID="cliente-propiedad-sintetico",
    AUTH0_CLIENT_SECRET="secreto-propiedad-sintetico",
    GEMINI_API_KEY="gemini-propiedad-sintetico",
    GEMINI_MODEL="gemini-propiedad-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=60,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="776655",
    PAYU_ACCOUNT_ID="556677",
    PAYU_API_KEY="api-key-propiedad-sintetica",
    PAYU_CONFIRMATION_SECRET="secreto-propiedad-sintetico",
    PAYU_RESPONSE_URL="https://tiza-propiedad.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-propiedad.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasPropiedadDeConversaciones(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.suscriptor, self.cliente_suscriptor = self.crear_usuario(
            "propietario-uno",
            "usuario_suscriptor",
        )
        self.otro_suscriptor, self.cliente_otro = self.crear_usuario(
            "propietario-dos",
            "usuario_suscriptor",
        )
        self.administrador, self.cliente_admin = self.crear_usuario(
            "administrador-propiedad",
            "administrador",
            es_staff=True,
        )

    def crear_usuario(self, nombre, rol, es_staff=False):
        usuario = get_user_model().objects.create_user(
            username=nombre,
            is_staff=es_staff,
        )
        usuario.set_unusable_password()
        usuario.save(update_fields=["password"])
        usuario.groups.add(Group.objects.get(name=rol))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://auth0-propiedad.test/",
            subject=f"auth0|{nombre}",
            name="Usuario sintético",
            institution="La misma institución",
        )
        plan = Plan.objects.get(slug="basico")
        ahora = timezone.now()
        intento = PaymentAttempt.objects.create(
            user=usuario,
            plan=plan,
            reference_sale=f"referencia-propiedad-{nombre}",
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.APPROVED,
            environment=PaymentAttempt.Environment.SANDBOX,
        )
        Subscription.objects.create(
            user=usuario,
            plan=plan,
            payment_attempt=intento,
            starts_at=ahora - timedelta(days=1),
            ends_at=ahora + timedelta(days=29),
            status=Subscription.Status.ACTIVE,
        )
        cliente = Client()
        cliente.force_login(usuario)
        return usuario, cliente

    def enviar(self, cliente, consulta, conversation_id=None):
        datos = {"consulta": consulta}
        if conversation_id is not None:
            datos["conversation_id"] = str(conversation_id)
        return cliente.post(
            "/api/consultas/",
            data=json.dumps(datos),
            content_type="application/json",
        )

    def crear_conversacion_de_usuario(self, cliente):
        servicio = FakeAIService(response="Respuesta propia sintética")
        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar(cliente, "Consulta inicial sintética")
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.json()["conversation_id"], servicio

    def test_conversacion_nueva_se_asocia_al_usuario_que_la_inicia(self):
        servicio = FakeAIService(response="Respuesta propia sintética")

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar(
                self.cliente_suscriptor,
                "Consulta privada sintética",
            )

        self.assertEqual(respuesta.status_code, 200)
        conversacion = Conversation.objects.get(
            pk=respuesta.json()["conversation_id"]
        )
        self.assertEqual(conversacion.owner_id, self.suscriptor.pk)
        self.assertEqual(len(servicio.calls), 1)

    def test_propietario_puede_continuar_su_contexto(self):
        conversacion_id, servicio = self.crear_conversacion_de_usuario(
            self.cliente_suscriptor
        )

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar(
                self.cliente_suscriptor,
                "Seguimiento propio sintético",
                conversacion_id,
            )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            servicio.calls[-1],
            [
                {"role": "user", "content": "Consulta inicial sintética"},
                {"role": "assistant", "content": "Respuesta propia sintética"},
                {"role": "user", "content": "Seguimiento propio sintético"},
            ],
        )
        self.assertEqual(
            Conversation.objects.get(pk=conversacion_id).owner_id,
            self.suscriptor.pk,
        )

    def test_otro_suscriptor_no_lee_ni_continua_la_conversacion(self):
        conversacion_id, servicio = self.crear_conversacion_de_usuario(
            self.cliente_suscriptor
        )
        cantidad_llamadas = len(servicio.calls)

        with patch("consultas.views.get_ai_service", return_value=servicio):
            ajena = self.enviar(
                self.cliente_otro,
                "Intento ajeno sintético",
                conversacion_id,
            )
            inexistente = self.enviar(
                self.cliente_otro,
                "Intento inexistente sintético",
                uuid.uuid4(),
            )

        self.assertEqual(ajena.status_code, 404)
        self.assertEqual(ajena.json(), inexistente.json())
        self.assertEqual(len(servicio.calls), cantidad_llamadas)
        self.assertNotIn("Consulta inicial sintética", ajena.content.decode())

    def test_administrador_tampoco_accede_a_conversaciones_ajenas(self):
        conversacion_id, servicio = self.crear_conversacion_de_usuario(
            self.cliente_suscriptor
        )
        cantidad_llamadas = len(servicio.calls)

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar(
                self.cliente_admin,
                "Intento administrativo sintético",
                conversacion_id,
            )

        self.assertEqual(respuesta.status_code, 404)
        self.assertNotIn("Consulta inicial sintética", respuesta.content.decode())
        self.assertEqual(len(servicio.calls), cantidad_llamadas)

    def test_conversacion_vencida_no_se_continua(self):
        conversacion_id, servicio = self.crear_conversacion_de_usuario(
            self.cliente_suscriptor
        )
        Conversation.objects.filter(pk=conversacion_id).update(
            expires_at=timezone.now()
        )
        cantidad_llamadas = len(servicio.calls)

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar(
                self.cliente_suscriptor,
                "Seguimiento vencido sintético",
                conversacion_id,
            )

        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(len(servicio.calls), cantidad_llamadas)
