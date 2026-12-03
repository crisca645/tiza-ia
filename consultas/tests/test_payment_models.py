from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from consultas.models import (
    PaymentAttempt,
    Plan,
    PayUTransaction,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-modelos-payu-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-modelos.test",
    AUTH0_CLIENT_ID="auth0-modelos-id",
    AUTH0_CLIENT_SECRET="auth0-modelos-secret",
    GEMINI_API_KEY="gemini-modelos-sintetica",
    GEMINI_MODEL="gemini-modelos-prueba",
    GEMINI_TIMEOUT_SECONDS=6,
    CONVERSATION_TTL_MINUTES=25,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="999888777666",
    PAYU_ACCOUNT_ID="666777",
    PAYU_API_KEY="api-modelos-sintetica",
    PAYU_CONFIRMATION_SECRET="hmac-modelos-sintetico",
    PAYU_RESPONSE_URL="https://tiza-modelos.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-modelos.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasModelosPago(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.usuario = get_user_model().objects.create_user(
            username="usuario-pago-sintetico"
        )
        self.plan = Plan.objects.get(slug="basico")

    def crear_intento(self, referencia="referencia-pago-sintetica"):
        return PaymentAttempt.objects.create(
            user=self.usuario,
            plan=self.plan,
            reference_sale=referencia,
            expected_amount=self.plan.price,
            currency=self.plan.currency,
            status=PaymentAttempt.Status.PENDING,
            environment=PaymentAttempt.Environment.SANDBOX,
        )

    def test_planes_iniciales_tienen_precio_y_periodo_exactos(self):
        planes = {
            plan.slug: plan
            for plan in Plan.objects.filter(slug__in=("basico", "avanzado"))
        }

        self.assertEqual(set(planes), {"basico", "avanzado"})
        self.assertEqual(planes["basico"].price, Decimal("20000.00"))
        self.assertEqual(planes["avanzado"].price, Decimal("100000.00"))
        for plan in planes.values():
            with self.subTest(plan=plan.slug):
                self.assertEqual(plan.currency, "COP")
                self.assertEqual(plan.period_months, 1)
                self.assertTrue(plan.is_active)

    def test_intento_guarda_propietario_plan_importe_y_estado_pendiente(self):
        intento = self.crear_intento()

        self.assertEqual(intento.user, self.usuario)
        self.assertEqual(intento.plan, self.plan)
        self.assertEqual(intento.expected_amount, Decimal("20000.00"))
        self.assertEqual(intento.currency, "COP")
        self.assertEqual(intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(intento.environment, PaymentAttempt.Environment.SANDBOX)
        self.assertIsNotNone(intento.created_at)
        self.assertIsNotNone(intento.updated_at)

    def test_referencia_de_venta_es_unica(self):
        self.crear_intento()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.crear_intento()

    def test_identificador_de_transaccion_payu_es_unico(self):
        intento = self.crear_intento()
        datos = {
            "payment_attempt": intento,
            "transaction_id": "transaccion-payu-sintetica",
            "provider_state": "4",
            "amount": intento.expected_amount,
            "currency": intento.currency,
            "signature_verified": True,
        }
        PayUTransaction.objects.create(**datos)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PayUTransaction.objects.create(**datos)

    def test_no_persiste_una_transaccion_con_firma_no_verificada(self):
        intento = self.crear_intento()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PayUTransaction.objects.create(
                    payment_attempt=intento,
                    transaction_id="transaccion-sin-firma-sintetica",
                    provider_state="4",
                    amount=intento.expected_amount,
                    currency=intento.currency,
                    signature_verified=False,
                )

    def test_un_intento_solo_puede_conceder_un_periodo(self):
        intento = self.crear_intento()
        inicio = timezone.now()
        datos = {
            "user": self.usuario,
            "plan": self.plan,
            "payment_attempt": intento,
            "starts_at": inicio,
            "ends_at": inicio + timedelta(days=30),
            "status": Subscription.Status.ACTIVE,
        }
        Subscription.objects.create(**datos)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Subscription.objects.create(**datos)

    def test_rechaza_estados_de_intento_no_definidos(self):
        intento = self.crear_intento()
        intento.status = "desconocido"

        with self.assertRaises(ValidationError):
            intento.full_clean()

    def test_suscripcion_requiere_estado_explicito(self):
        intento = self.crear_intento()
        inicio = timezone.now()
        suscripcion = Subscription(
            user=self.usuario,
            plan=self.plan,
            payment_attempt=intento,
            starts_at=inicio,
            ends_at=inicio + timedelta(days=30),
        )

        with self.assertRaises(ValidationError):
            suscripcion.full_clean()
