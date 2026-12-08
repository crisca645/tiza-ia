import json
import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import (
    Conversation,
    ExternalIdentity,
    Message,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-historial-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-historial.test",
    AUTH0_CLIENT_ID="auth0-historial-id",
    AUTH0_CLIENT_SECRET="auth0-historial-secret",
    GEMINI_API_KEY="gemini-historial-sintetica",
    DJANGO_HTTPS_ENABLED=False,
)
class PruebasHistorialDeConsultas(CryptoTestSettingsMixin, TestCase):
    def crear_usuario(self, nombre):
        usuario = get_user_model().objects.create_user(username=nombre)
        usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://proveedor-pruebas.invalid/",
            subject=f"sub-{nombre}",
            name=f"Nombre {nombre}",
            institution="Institución de prueba",
        )
        plan = Plan.objects.get(slug="basico")
        intento = PaymentAttempt.objects.create(
            user=usuario,
            plan=plan,
            reference_sale=f"ref-{nombre}",
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.APPROVED,
        )
        ahora = timezone.now()
        Subscription.objects.create(
            user=usuario,
            plan=plan,
            payment_attempt=intento,
            starts_at=ahora - timedelta(days=1),
            ends_at=ahora + timedelta(days=29),
            status=Subscription.Status.ACTIVE,
        )
        return usuario

    def crear_conversacion(self, usuario, pregunta, respuesta, dias=30):
        conversacion = Conversation.objects.create(
            owner=usuario,
            expires_at=timezone.now() + timedelta(days=dias),
        )
        Message.objects.create(
            conversation=conversacion, sequence=1, role="user", content=pregunta
        )
        Message.objects.create(
            conversation=conversacion, sequence=2, role="assistant", content=respuesta
        )
        return conversacion

    def setUp(self):
        super().setUp()
        self.usuario = self.crear_usuario("historial-a")
        self.otro = self.crear_usuario("historial-b")
        self.client.force_login(self.usuario)

    def datos_abiertos(self, respuesta):
        coincidencia = re.search(
            r'<script id="datos-conversacion" type="application/json">(.*?)</script>',
            respuesta.content.decode("utf-8"),
            re.S,
        )
        return json.loads(coincidencia.group(1)) if coincidencia else None

    def test_lista_las_consultas_propias_con_su_titulo(self):
        self.crear_conversacion(self.usuario, "¿Cómo expulsar a un estudiante?", "R1")

        respuesta = self.client.get("/")

        self.assertContains(respuesta, "Mis consultas")
        self.assertContains(respuesta, "¿Cómo expulsar a un estudiante?")
        self.assertNotContains(respuesta, "Todavía no tienes consultas guardadas.")
        self.assertIsNone(self.datos_abiertos(respuesta))

    def test_sin_consultas_muestra_un_mensaje_vacio(self):
        respuesta = self.client.get("/")

        self.assertContains(respuesta, "Todavía no tienes consultas guardadas.")

    def test_no_muestra_consultas_de_otras_personas(self):
        ajena = self.crear_conversacion(self.otro, "Consulta secreta ajena", "RX")

        respuesta = self.client.get("/")
        self.assertNotContains(respuesta, "Consulta secreta ajena")

        abierta = self.client.get(f"/?c={ajena.id}")
        self.assertNotContains(abierta, "Consulta secreta ajena")
        self.assertNotContains(abierta, "RX")
        self.assertIsNone(self.datos_abiertos(abierta))

    def test_no_lista_consultas_vencidas(self):
        self.crear_conversacion(self.usuario, "Consulta vieja vencida", "R", dias=-1)

        respuesta = self.client.get("/")

        self.assertNotContains(respuesta, "Consulta vieja vencida")

    def test_abre_una_consulta_guardada_con_todos_sus_mensajes(self):
        conversacion = self.crear_conversacion(
            self.usuario, "Pregunta guardada", "Respuesta guardada"
        )

        respuesta = self.client.get(f"/?c={conversacion.id}")

        datos = self.datos_abiertos(respuesta)
        self.assertEqual(datos["id"], str(conversacion.id))
        self.assertEqual(
            datos["mensajes"],
            [
                {"rol": "user", "contenido": "Pregunta guardada"},
                {"rol": "assistant", "contenido": "Respuesta guardada"},
            ],
        )
        self.assertContains(respuesta, 'aria-current="true"')

    def test_identificador_invalido_se_ignora(self):
        respuesta = self.client.get("/?c=no-es-un-uuid")

        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(self.datos_abiertos(respuesta))

    def test_contenido_html_no_se_inserta_sin_escapar(self):
        conversacion = self.crear_conversacion(
            self.usuario, "<script>alert(1)</script>", "<img src=x onerror=alert(1)>"
        )

        respuesta = self.client.get(f"/?c={conversacion.id}")
        contenido = respuesta.content.decode("utf-8")

        self.assertNotIn("<script>alert(1)</script>", contenido)
        self.assertNotIn("<img src=x", contenido)

    def test_elimina_una_consulta_propia(self):
        conversacion = self.crear_conversacion(self.usuario, "Para borrar", "R")

        respuesta = self.client.post(f"/consultas/{conversacion.id}/eliminar/")

        self.assertRedirects(respuesta, "/", fetch_redirect_response=False)
        self.assertFalse(Conversation.objects.filter(pk=conversacion.pk).exists())
        self.assertFalse(Message.objects.filter(conversation_id=conversacion.pk).exists())

    def test_no_puede_eliminar_consultas_de_otra_persona(self):
        ajena = self.crear_conversacion(self.otro, "Ajena", "R")

        respuesta = self.client.post(f"/consultas/{ajena.id}/eliminar/")

        self.assertEqual(respuesta.status_code, 404)
        self.assertTrue(Conversation.objects.filter(pk=ajena.pk).exists())

    def test_eliminar_exige_post_y_sesion(self):
        conversacion = self.crear_conversacion(self.usuario, "Mía", "R")

        self.assertEqual(
            self.client.get(f"/consultas/{conversacion.id}/eliminar/").status_code,
            405,
        )
        self.client.logout()
        respuesta = self.client.post(f"/consultas/{conversacion.id}/eliminar/")
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/login/", respuesta["Location"])
        self.assertTrue(Conversation.objects.filter(pk=conversacion.pk).exists())
