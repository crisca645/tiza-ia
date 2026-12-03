import os
import socket
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings

from consultas.models import PaymentAttempt, Plan, Subscription
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-simulador-payu-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-simulador.test",
    AUTH0_CLIENT_ID="auth0-simulador-id",
    AUTH0_CLIENT_SECRET="auth0-simulador-secret",
    GEMINI_API_KEY="gemini-simulador-sintetica",
    GEMINI_MODEL="gemini-simulador-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="123123",
    PAYU_ACCOUNT_ID="321321",
    PAYU_API_KEY="api-key-real-no-usar-en-prueba",
    PAYU_CONFIRMATION_SECRET="secreto-real-no-usar-en-prueba",
    PAYU_RESPONSE_URL="https://tiza-simulador.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-simulador.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasSimuladorConfirmacionPayU(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        usuario = get_user_model().objects.create_user(
            username="usuario-simulador-payu",
        )
        plan = Plan.objects.get(slug="basico")
        self.intento = PaymentAttempt.objects.create(
            user=usuario,
            plan=plan,
            reference_sale="referencia-simulador-sintetica",
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.PENDING,
            environment=PaymentAttempt.Environment.SANDBOX,
        )

    def entorno_sintetico(self):
        return patch.dict(
            os.environ,
            {
                "PAYU_TEST_MERCHANT_ID": "909090",
                "PAYU_TEST_API_KEY": "api-key-local-sintetica",
                "PAYU_TEST_CONFIRMATION_SECRET": "secreto-local-sintetico",
            },
        )

    def test_envia_firma_sintetica_por_cliente_local_sin_sockets(self):
        salida = StringIO()

        with self.entorno_sintetico(), patch(
            "socket.socket",
            side_effect=AssertionError("El simulador no debe abrir sockets."),
        ):
            call_command(
                "simular_confirmacion_payu",
                reference_sale=self.intento.reference_sale,
                stdout=salida,
            )

        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.APPROVED)
        self.assertEqual(Subscription.objects.count(), 1)
        self.assertIn("approved", salida.getvalue())
        self.assertNotIn("api-key-local-sintetica", salida.getvalue())
        self.assertNotIn("secreto-local-sintetico", salida.getvalue())

    def test_exige_claves_sinteticas_explicitas(self):
        salida = StringIO()
        with patch.dict(
            os.environ,
            {
                "PAYU_TEST_MERCHANT_ID": "",
                "PAYU_TEST_API_KEY": "",
                "PAYU_TEST_CONFIRMATION_SECRET": "",
            },
        ):
            with self.assertRaises(CommandError):
                call_command(
                    "simular_confirmacion_payu",
                    reference_sale=self.intento.reference_sale,
                    stdout=salida,
                )

        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(Subscription.objects.count(), 0)

    @override_settings(
        PAYU_ENV="production",
        PAYU_PRODUCTION_URL="https://payu-production.synthetic.test/checkout",
    )
    def test_se_niega_a_operar_fuera_de_sandbox(self):
        salida = StringIO()
        with self.entorno_sintetico():
            with self.assertRaises(CommandError):
                call_command(
                    "simular_confirmacion_payu",
                    reference_sale=self.intento.reference_sale,
                    stdout=salida,
                )

        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(Subscription.objects.count(), 0)
