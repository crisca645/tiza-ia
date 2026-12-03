import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import (
    ExternalIdentity,
    Message,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin
from consultas.tests.fakes import FakeAIService


@override_settings(
    SECRET_KEY="django-vistas-proteccion-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-vistas-proteccion.test",
    AUTH0_CLIENT_ID="auth0-vistas-proteccion-id",
    AUTH0_CLIENT_SECRET="auth0-vistas-proteccion-secret",
    GEMINI_API_KEY="gemini-vistas-proteccion-sintetica",
    GEMINI_MODEL="gemini-vistas-proteccion-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="776633",
    PAYU_ACCOUNT_ID="336677",
    PAYU_API_KEY="api-key-vistas-proteccion",
    PAYU_CONFIRMATION_SECRET="secreto-vistas-proteccion",
    PAYU_RESPONSE_URL="https://tiza-proteccion.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-proteccion.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasVistasProteccion(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.usuario = get_user_model().objects.create_user(
            username="usuario-vistas-cifradas",
        )
        self.usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        self.identidad = ExternalIdentity.objects.create(
            user=self.usuario,
            issuer="https://auth0.test.local/",
            subject="auth0|vistas-cifradas",
            name="Nombre de perfil sintético",
            institution="Institución de perfil sintética",
        )
        plan = Plan.objects.get(slug="basico")
        ahora = timezone.now()
        intento = PaymentAttempt.objects.create(
            user=self.usuario,
            plan=plan,
            reference_sale="referencia-vistas-proteccion",
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.APPROVED,
            environment=PaymentAttempt.Environment.SANDBOX,
        )
        Subscription.objects.create(
            user=self.usuario,
            plan=plan,
            payment_attempt=intento,
            starts_at=ahora - timedelta(days=1),
            ends_at=ahora + timedelta(days=29),
            status=Subscription.Status.ACTIVE,
        )
        self.client.force_login(self.usuario)

    def test_api_no_llama_a_gemini_ni_guarda_si_falta_la_clave(self):
        servicio = FakeAIService()

        with override_settings(ENCRYPTION_KEY="", ENCRYPTION_OLD_KEYS=()):
            with patch("consultas.views.get_ai_service", return_value=servicio):
                respuesta = self.client.post(
                    "/api/consultas/",
                    data=json.dumps({"consulta": "Consulta centinela sensible"}),
                    content_type="application/json",
                )

        self.assertEqual(respuesta.status_code, 503)
        self.assertEqual(respuesta.json()["error"], "proteccion_no_disponible")
        self.assertNotIn(
            "Consulta centinela sensible",
            respuesta.content.decode("utf-8"),
        )
        self.assertEqual(servicio.calls, [])
        self.assertEqual(Message.objects.count(), 0)

    def test_perfil_recupera_datos_legibles_para_su_propietario(self):
        respuesta = self.client.get("/cuenta/perfil/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Nombre de perfil sintético")
        self.assertContains(respuesta, "Institución de perfil sintética")

    def test_pagina_consulta_falla_de_forma_controlada_si_falta_la_clave(self):
        with override_settings(ENCRYPTION_KEY="", ENCRYPTION_OLD_KEYS=()):
            respuesta = self.client.get("/")

        self.assertEqual(respuesta.status_code, 503)
        self.assertNotIn(
            "Institución de perfil sintética",
            respuesta.content.decode("utf-8"),
        )

    def test_perfil_no_guarda_en_claro_si_falta_la_clave(self):
        with override_settings(ENCRYPTION_KEY="", ENCRYPTION_OLD_KEYS=()):
            respuesta = self.client.post(
                "/cuenta/perfil/",
                data=json.dumps({"institution": "Nueva institución sensible"}),
                content_type="application/json",
            )

        self.assertEqual(respuesta.status_code, 503)
        self.assertEqual(respuesta.json()["error"], "proteccion_no_disponible")
        self.assertNotIn(
            "Nueva institución sensible",
            respuesta.content.decode("utf-8"),
        )
        self.identidad.refresh_from_db()
        self.assertEqual(
            self.identidad.institution,
            "Institución de perfil sintética",
        )

    def test_falla_al_descifrar_sin_exponer_el_valor_en_respuesta_ni_logs(self):
        token_corrupto = "enc:v1:centinela-cifrado-corrupto"
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE consultas_externalidentity SET institution = %s "
                "WHERE id = %s",
                [token_corrupto, self.identidad.pk],
            )

        with self.assertLogs("consultas.auth_views", level="WARNING") as registros:
            respuesta = self.client.get("/cuenta/perfil/")

        self.assertEqual(respuesta.status_code, 503)
        self.assertNotIn(token_corrupto, respuesta.content.decode("utf-8"))
        self.assertNotIn(token_corrupto, "\n".join(registros.output))
