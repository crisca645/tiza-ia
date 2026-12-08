import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.documentos_views import AVISO_REVISION, LARGO_MAXIMO_CASO
from consultas.models import (
    Conversation,
    ExternalIdentity,
    Message,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.services.base import AIServiceError, AIServiceTimeoutError
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


class ServicioFalso:
    def __init__(self, respuesta="# Resolución\n\nTexto del borrador", error=None):
        self.respuesta = respuesta
        self.error = error
        self.llamadas = []

    def generate(self, mensajes):
        self.llamadas.append(mensajes)
        if self.error:
            raise self.error
        return self.respuesta


@override_settings(
    SECRET_KEY="django-documentos-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-documentos.test",
    AUTH0_CLIENT_ID="auth0-documentos-id",
    AUTH0_CLIENT_SECRET="auth0-documentos-secret",
    GEMINI_API_KEY="gemini-documentos-sintetica",
    DJANGO_HTTPS_ENABLED=False,
)
class PruebasGeneracionDeDocumentos(CryptoTestSettingsMixin, TestCase):
    def crear_usuario(self, nombre, plan_slug):
        usuario = get_user_model().objects.create_user(username=nombre)
        usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://proveedor-pruebas.invalid/",
            subject=f"sub-{nombre}",
            name=f"Nombre {nombre}",
            institution="Institución de prueba",
        )
        plan = Plan.objects.get(slug=plan_slug)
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

    def setUp(self):
        super().setUp()
        self.avanzado = self.crear_usuario("doc-avanzado", "avanzado")
        self.basico = self.crear_usuario("doc-basico", "basico")
        self.client.force_login(self.avanzado)

    def generar(self, **cambios):
        datos = {"tipo": "resolucion_rectoral", "caso": "Adoptar el calendario académico."}
        datos.update(cambios)
        return self.client.post(
            "/api/documentos/",
            data=json.dumps(datos),
            content_type="application/json",
        )

    def test_plan_avanzado_ve_la_pagina_y_el_enlace(self):
        respuesta = self.client.get("/documentos/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Generar un documento")
        self.assertContains(respuesta, 'id="formulario-documento"')
        self.assertContains(respuesta, "Resolución rectoral")
        self.assertContains(respuesta, "documentos.js")
        self.assertContains(respuesta, ">Documentos</a>")

    def test_plan_basico_ve_aviso_de_plan_avanzado_y_no_el_formulario(self):
        self.client.force_login(self.basico)

        respuesta = self.client.get("/documentos/")

        self.assertEqual(respuesta.status_code, 403)
        self.assertContains(respuesta, "Función del Plan Avanzado", status_code=403)
        self.assertNotContains(respuesta, "formulario-documento", status_code=403)

    def test_plan_basico_no_puede_usar_la_api_ni_se_llama_a_la_ia(self):
        self.client.force_login(self.basico)
        servicio = ServicioFalso()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.generar()

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["error"], "plan_avanzado_requerido")
        self.assertEqual(servicio.llamadas, [])
        self.assertEqual(Conversation.objects.count(), 0)

    def test_sin_sesion_se_redirige_o_se_rechaza(self):
        self.client.logout()

        self.assertEqual(self.client.get("/documentos/").status_code, 302)
        self.assertEqual(self.generar().status_code, 401)

    def test_suscripcion_vencida_no_da_acceso(self):
        Subscription.objects.filter(user=self.avanzado).update(
            ends_at=timezone.now() - timedelta(minutes=1)
        )

        self.assertEqual(self.client.get("/documentos/").status_code, 403)
        self.assertEqual(self.generar().status_code, 403)

    def test_genera_guarda_cifrado_y_agrega_el_aviso_de_revision(self):
        servicio = ServicioFalso()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.generar()

        self.assertEqual(respuesta.status_code, 200)
        conversacion = Conversation.objects.get(owner=self.avanzado)
        self.assertEqual(respuesta.json(), {"conversation_id": str(conversacion.id)})
        usuario, asistente = list(conversacion.messages.order_by("sequence"))
        self.assertEqual(
            usuario.content,
            "Redactar resolución rectoral: Adoptar el calendario académico.",
        )
        self.assertIn("Texto del borrador", asistente.content)
        self.assertTrue(asistente.content.endswith(AVISO_REVISION))
        instruccion = servicio.llamadas[0][0]["content"]
        self.assertIn("Adoptar el calendario académico.", instruccion)
        self.assertIn("resolución rectoral", instruccion)
        self.assertIn("No inventes", instruccion)

    def test_el_documento_aparece_en_el_historial_y_se_puede_reabrir(self):
        with patch("consultas.views.get_ai_service", return_value=ServicioFalso()):
            identificador = self.generar().json()["conversation_id"]

        pagina = self.client.get("/")
        abierta = self.client.get(f"/?c={identificador}")

        self.assertContains(pagina, "Redactar resolución rectoral")
        self.assertContains(abierta, "datos-conversacion")

    def test_otra_persona_no_ve_el_documento(self):
        with patch("consultas.views.get_ai_service", return_value=ServicioFalso()):
            identificador = self.generar().json()["conversation_id"]
        self.client.force_login(self.basico)

        pagina = self.client.get(f"/?c={identificador}")

        self.assertNotContains(pagina, "Redactar resolución rectoral")

    def test_valida_tipo_caso_y_campos(self):
        servicio = ServicioFalso()
        casos = [
            ({"tipo": "inventado"}, "tipo_invalido"),
            ({"tipo": 5}, "tipo_invalido"),
            ({"caso": "   "}, "caso_vacio"),
            ({"caso": None}, "caso_vacio"),
            ({"caso": "x" * (LARGO_MAXIMO_CASO + 1)}, "caso_demasiado_largo"),
        ]
        with patch("consultas.views.get_ai_service", return_value=servicio):
            for cambios, codigo in casos:
                with self.subTest(codigo=codigo, cambios=list(cambios)):
                    respuesta = self.generar(**cambios)
                    self.assertEqual(respuesta.status_code, 400)
                    self.assertEqual(respuesta.json()["error"], codigo)
            extra = self.client.post(
                "/api/documentos/",
                data=json.dumps({"tipo": "circular", "caso": "x", "extra": 1}),
                content_type="application/json",
            )
            self.assertEqual(extra.status_code, 400)
            roto = self.client.post(
                "/api/documentos/", data="no json", content_type="application/json"
            )
            self.assertEqual(roto.status_code, 400)

        self.assertEqual(servicio.llamadas, [])
        self.assertEqual(Conversation.objects.count(), 0)

    def test_solo_acepta_post(self):
        self.assertEqual(self.client.get("/api/documentos/").status_code, 405)

    def test_errores_del_proveedor_no_guardan_nada(self):
        for error, estado in (
            (AIServiceTimeoutError("lento"), 504),
            (AIServiceError("falla"), 502),
        ):
            with self.subTest(estado=estado):
                with patch(
                    "consultas.views.get_ai_service",
                    return_value=ServicioFalso(error=error),
                ):
                    self.assertEqual(self.generar().status_code, estado)
        with patch("consultas.views.get_ai_service", return_value=ServicioFalso(respuesta="  ")):
            self.assertEqual(self.generar().status_code, 502)
        self.assertEqual(Conversation.objects.count(), 0)
        self.assertEqual(Message.objects.count(), 0)
