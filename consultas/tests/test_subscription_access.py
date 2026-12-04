import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import (
    ExternalIdentity,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin
from consultas.tests.fakes import FakeAIService


@override_settings(
    SECRET_KEY="django-acceso-suscripcion-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-acceso-suscripcion.test",
    AUTH0_CLIENT_ID="auth0-acceso-suscripcion-id",
    AUTH0_CLIENT_SECRET="auth0-acceso-suscripcion-secret",
    GEMINI_API_KEY="gemini-acceso-suscripcion-sintetica",
    GEMINI_MODEL="gemini-acceso-suscripcion-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="668899",
    PAYU_ACCOUNT_ID="889966",
    PAYU_API_KEY="api-key-acceso-suscripcion",
    PAYU_CONFIRMATION_SECRET="secreto-acceso-suscripcion",
    PAYU_RESPONSE_URL="https://tiza-acceso.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-acceso.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasAccesoPorSuscripcion(CryptoTestSettingsMixin, TestCase):
    def crear_usuario(self, nombre, rol="usuario_suscriptor"):
        usuario = get_user_model().objects.create_user(username=nombre)
        if rol:
            usuario.groups.add(Group.objects.get(name=rol))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://auth0-acceso-suscripcion.test/",
            subject=f"auth0|{nombre}",
            name="Usuario sintético",
            institution="Institución sintética",
        )
        cliente = self.client_class()
        cliente.force_login(usuario)
        return usuario, cliente

    def agregar_suscripcion(
        self,
        usuario,
        *,
        inicio=None,
        fin=None,
        estado=Subscription.Status.ACTIVE,
        referencia="referencia-acceso-sintetica",
    ):
        ahora = timezone.now()
        inicio = inicio or ahora - timedelta(days=1)
        fin = fin or ahora + timedelta(days=29)
        plan = Plan.objects.get(slug="basico")
        intento = PaymentAttempt.objects.create(
            user=usuario,
            plan=plan,
            reference_sale=referencia,
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.APPROVED,
            environment=PaymentAttempt.Environment.SANDBOX,
        )
        return Subscription.objects.create(
            user=usuario,
            plan=plan,
            payment_attempt=intento,
            starts_at=inicio,
            ends_at=fin,
            status=estado,
        )

    def consultar(self, cliente):
        return cliente.post(
            "/api/consultas/",
            data=json.dumps({"consulta": "Consulta sintética de acceso"}),
            content_type="application/json",
        )

    def test_usuario_sin_suscripcion_recibe_json_403_sin_invocar_gemini(self):
        _, cliente = self.crear_usuario("sin-suscripcion-acceso")
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.consultar(cliente)

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["error"], "suscripcion_requerida")
        self.assertEqual(servicio.calls, [])

    def test_intento_pendiente_no_concede_acceso(self):
        usuario, cliente = self.crear_usuario("pago-pendiente-acceso")
        plan = Plan.objects.get(slug="basico")
        PaymentAttempt.objects.create(
            user=usuario,
            plan=plan,
            reference_sale="referencia-pendiente-acceso",
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.PENDING,
            environment=PaymentAttempt.Environment.SANDBOX,
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.consultar(cliente)

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["error"], "suscripcion_requerida")
        self.assertEqual(servicio.calls, [])

    def test_suscripcion_vencida_o_futura_no_concede_acceso(self):
        casos = (
            (
                "suscripcion-vencida-acceso",
                timezone.now() - timedelta(days=60),
                timezone.now() - timedelta(days=30),
                Subscription.Status.ACTIVE,
            ),
            (
                "suscripcion-futura-acceso",
                timezone.now() + timedelta(days=1),
                timezone.now() + timedelta(days=31),
                Subscription.Status.SCHEDULED,
            ),
        )
        for indice, (nombre, inicio, fin, estado) in enumerate(casos, start=1):
            with self.subTest(nombre=nombre):
                usuario, cliente = self.crear_usuario(nombre)
                self.agregar_suscripcion(
                    usuario,
                    inicio=inicio,
                    fin=fin,
                    estado=estado,
                    referencia=f"referencia-fecha-acceso-{indice}",
                )
                servicio = FakeAIService()

                with patch(
                    "consultas.views.get_ai_service",
                    return_value=servicio,
                ):
                    respuesta = self.consultar(cliente)

                self.assertEqual(respuesta.status_code, 403)
                self.assertEqual(
                    respuesta.json()["error"],
                    "suscripcion_requerida",
                )
                self.assertEqual(servicio.calls, [])

    def test_suscripcion_de_otra_cuenta_no_concede_acceso(self):
        usuario, cliente = self.crear_usuario("sin-periodo-propio")
        otra_cuenta, _ = self.crear_usuario("propietario-periodo-ajeno")
        self.agregar_suscripcion(
            otra_cuenta,
            referencia="referencia-periodo-ajeno",
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.consultar(cliente)

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["error"], "suscripcion_requerida")
        self.assertEqual(servicio.calls, [])
        self.assertFalse(
            Subscription.objects.filter(user=usuario).exists()
        )

    def test_periodo_vigente_propio_permite_consultar(self):
        usuario, cliente = self.crear_usuario("suscriptor-vigente-acceso")
        self.agregar_suscripcion(
            usuario,
            referencia="referencia-vigente-acceso",
        )
        servicio = FakeAIService(response="Respuesta sintética autorizada")

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.consultar(cliente)

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["respuesta"], "Respuesta sintética autorizada")
        self.assertEqual(len(servicio.calls), 1)

    def test_administrador_tambien_necesita_suscripcion_vigente(self):
        _, cliente = self.crear_usuario(
            "administrador-sin-suscripcion",
            rol="administrador",
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.consultar(cliente)

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()["error"], "suscripcion_requerida")
        self.assertEqual(servicio.calls, [])

    def test_pagina_de_consulta_bloquea_a_quien_no_tiene_periodo_vigente(self):
        _, cliente = self.crear_usuario("pagina-sin-suscripcion")

        respuesta = cliente.get("/")

        self.assertEqual(respuesta.status_code, 403)
        self.assertTemplateUsed(
            respuesta,
            "consultas/suscripcion_requerida.html",
        )
        self.assertTemplateUsed(respuesta, "consultas/base.html")
        self.assertContains(
            respuesta,
            "Necesitas una suscripción activa para usar las consultas",
            status_code=403,
        )
        self.assertContains(
            respuesta,
            'href="/suscripciones/"',
            status_code=403,
        )
