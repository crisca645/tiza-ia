from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import PaymentAttempt, Plan, Subscription
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-retorno-pago-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-retorno.test",
    AUTH0_CLIENT_ID="auth0-retorno-id",
    AUTH0_CLIENT_SECRET="auth0-retorno-secret",
    GEMINI_API_KEY="gemini-retorno-sintetica",
    GEMINI_MODEL="gemini-retorno-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="555444333222",
    PAYU_ACCOUNT_ID="444333",
    PAYU_API_KEY="api-key-retorno-sintetica",
    PAYU_CONFIRMATION_SECRET="",
    PAYU_RESPONSE_URL="https://tiza-retorno.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-retorno.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasRetornoPago(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.usuario = get_user_model().objects.create_user(
            username="usuario-retorno-pago",
        )
        self.otro_usuario = get_user_model().objects.create_user(
            username="otro-usuario-retorno",
        )
        self.client.force_login(self.usuario)
        self.intento = PaymentAttempt.objects.create(
            user=self.usuario,
            plan=Plan.objects.get(slug="basico"),
            reference_sale="referencia-retorno-sintetica",
            expected_amount="20000.00",
            currency="COP",
            status=PaymentAttempt.Status.PENDING,
            environment=PaymentAttempt.Environment.SANDBOX,
        )

    def test_retorno_no_confia_en_estado_aprobado_del_navegador(self):
        respuesta = self.client.get(
            "/suscripciones/pagos/retorno/",
            {
                "referenceCode": self.intento.reference_sale,
                "transactionState": "4",
                "lapTransactionState": "APPROVED",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Pendiente de confirmación")
        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_abandono_del_navegador_solo_cambia_el_mensaje_de_vista(self):
        respuesta = self.client.get(
            "/suscripciones/pagos/retorno/",
            {
                "referenceCode": self.intento.reference_sale,
                "lapResponseCode": "ABANDONED_TRANSACTION",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "cancel")
        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_otro_usuario_no_puede_ver_el_resultado(self):
        self.client.force_login(self.otro_usuario)

        respuesta = self.client.get(
            "/suscripciones/pagos/retorno/",
            {"referenceCode": self.intento.reference_sale},
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_propietario_ve_solo_el_estado_persistido(self):
        self.intento.status = PaymentAttempt.Status.REJECTED
        self.intento.save(update_fields=["status", "updated_at"])

        respuesta = self.client.get(
            "/suscripciones/pagos/retorno/",
            {
                "referenceCode": self.intento.reference_sale,
                "transactionState": "4",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Rechazado")
        self.assertNotContains(respuesta, "Aprobado")

    def test_retorno_sin_referencia_del_usuario_no_revela_datos(self):
        intento_ajeno = PaymentAttempt.objects.create(
            user=self.otro_usuario,
            plan=self.intento.plan,
            reference_sale="referencia-ajena-sintetica",
            expected_amount=self.intento.expected_amount,
            currency=self.intento.currency,
            status=PaymentAttempt.Status.APPROVED,
            environment=PaymentAttempt.Environment.SANDBOX,
        )
        Subscription.objects.create(
            user=self.otro_usuario,
            plan=intento_ajeno.plan,
            payment_attempt=intento_ajeno,
            starts_at=timezone.now(),
            ends_at=timezone.now() + timedelta(days=30),
            status=Subscription.Status.ACTIVE,
        )

        respuesta = self.client.get(
            "/suscripciones/pagos/retorno/",
            {"referenceCode": intento_ajeno.reference_sale},
        )

        self.assertEqual(respuesta.status_code, 404)
        self.assertNotIn(
            "referencia-ajena-sintetica",
            respuesta.content.decode("utf-8"),
        )
