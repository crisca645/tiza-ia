import hashlib
import hmac
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings

from consultas.models import (
    PayUTransaction,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-confirmacion-payu-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-confirmacion.test",
    AUTH0_CLIENT_ID="auth0-confirmacion-id",
    AUTH0_CLIENT_SECRET="auth0-confirmacion-secret",
    GEMINI_API_KEY="gemini-confirmacion-sintetica",
    GEMINI_MODEL="gemini-confirmacion-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="221199",
    PAYU_ACCOUNT_ID="119922",
    PAYU_API_KEY="api-key-confirmacion-sintetica",
    PAYU_CONFIRMATION_SECRET="secreto-confirmacion-sintetico",
    PAYU_RESPONSE_URL="https://tiza-confirmacion.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-confirmacion.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasConfirmacionPayU(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.usuario = get_user_model().objects.create_user(
            username="usuario-confirmacion-payu",
        )
        self.plan = Plan.objects.get(slug="basico")
        self.intento = self.crear_intento()
        self.cliente = Client(enforce_csrf_checks=True)

    def crear_intento(self, referencia="referencia-confirmacion-sintetica"):
        return PaymentAttempt.objects.create(
            user=self.usuario,
            plan=self.plan,
            reference_sale=referencia,
            expected_amount=self.plan.price,
            currency=self.plan.currency,
            status=PaymentAttempt.Status.PENDING,
            environment=PaymentAttempt.Environment.SANDBOX,
        )

    def payload_firmado(self, **cambios):
        datos = {
            "merchant_id": "221199",
            "reference_sale": self.intento.reference_sale,
            "value": "20000.00",
            "currency": "COP",
            "state_pol": "4",
            "transaction_id": "tx-confirmacion-0001",
            "reference_pol": "ref-pol-sintetica-0001",
            "cc_number": "4111111111111111",
        }
        datos.update(cambios)
        valor_firmado = datos["value"]
        parte_decimal = valor_firmado.partition(".")[2]
        if len(parte_decimal) == 2 and parte_decimal.endswith("0"):
            valor_firmado = f"{valor_firmado[:-1]}"
        cadena = "~".join(
            (
                "api-key-confirmacion-sintetica",
                datos["merchant_id"],
                datos["reference_sale"],
                valor_firmado,
                datos["currency"],
                datos["state_pol"],
            )
        )
        datos["sign"] = hmac.new(
            b"secreto-confirmacion-sintetico",
            cadena.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return datos

    def enviar_confirmacion(self, datos):
        return self.cliente.post(
            "/suscripciones/pagos/confirmacion/",
            data=urlencode(datos),
            content_type="application/x-www-form-urlencoded",
        )

    def test_intento_sigue_pendiente_sin_notificacion_del_proveedor(self):
        self.assertEqual(self.intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(PayUTransaction.objects.count(), 0)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_confirmacion_aprobada_valida_concede_un_periodo(self):
        respuesta = self.enviar_confirmacion(self.payload_firmado())

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.content, b"OK")
        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.APPROVED)
        evento = PayUTransaction.objects.get()
        self.assertTrue(evento.signature_verified)
        self.assertEqual(evento.transaction_id, "tx-confirmacion-0001")
        self.assertEqual(evento.amount, self.plan.price)
        self.assertEqual(evento.currency, "COP")
        self.assertEqual(Subscription.objects.count(), 1)

    def test_confirmaciones_rechazadas_expiradas_y_desconocidas_no_conceden_acceso(self):
        casos = (
            ("6", PaymentAttempt.Status.REJECTED),
            ("5", PaymentAttempt.Status.EXPIRED),
            ("17", PaymentAttempt.Status.PENDING),
        )
        for indice, (estado, esperado) in enumerate(casos, start=1):
            with self.subTest(state_pol=estado):
                intento = self.crear_intento(f"referencia-estado-{indice}")
                self.intento = intento
                respuesta = self.enviar_confirmacion(
                    self.payload_firmado(
                        state_pol=estado,
                        transaction_id=f"tx-estado-{indice}",
                    )
                )

                self.assertEqual(respuesta.status_code, 200)
                intento.refresh_from_db()
                self.assertEqual(intento.status, esperado)
                self.assertFalse(
                    Subscription.objects.filter(payment_attempt=intento).exists()
                )

    def test_firma_invalida_no_actualiza_ni_persiste_la_confirmacion(self):
        datos = self.payload_firmado()
        datos["sign"] = "0" * 64

        respuesta = self.enviar_confirmacion(datos)

        self.assertEqual(respuesta.status_code, 400)
        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(PayUTransaction.objects.count(), 0)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_monto_moneda_comercio_y_referencia_deben_coincidir(self):
        casos = (
            {"value": "20001.00"},
            {"currency": "USD"},
            {"merchant_id": "otro-comercio"},
            {"reference_sale": "referencia-inexistente"},
        )
        for indice, cambios in enumerate(casos, start=1):
            with self.subTest(cambios=cambios):
                datos = self.payload_firmado(
                    transaction_id=f"tx-invalido-{indice}",
                    **cambios,
                )
                respuesta = self.enviar_confirmacion(datos)

                self.assertEqual(respuesta.status_code, 400)
                self.intento.refresh_from_db()
                self.assertEqual(self.intento.status, PaymentAttempt.Status.PENDING)
                self.assertFalse(
                    PayUTransaction.objects.filter(
                        transaction_id=f"tx-invalido-{indice}"
                    ).exists()
                )

    def test_confirmacion_repetida_no_se_procesa_dos_veces(self):
        datos = self.payload_firmado()

        primera = self.enviar_confirmacion(datos)
        segunda = self.enviar_confirmacion(datos)

        self.assertEqual(primera.status_code, 200)
        self.assertEqual(segunda.status_code, 200)
        self.assertEqual(PayUTransaction.objects.count(), 1)
        self.assertEqual(Subscription.objects.count(), 1)

    def test_reintento_con_nuevo_transaction_id_puede_aprobar_una_vez(self):
        rechazada = self.payload_firmado(
            state_pol="6",
            transaction_id="tx-reintento-rechazado",
        )
        aprobada = self.payload_firmado(
            state_pol="4",
            transaction_id="tx-reintento-aprobado",
        )

        self.assertEqual(self.enviar_confirmacion(rechazada).status_code, 200)
        self.assertEqual(self.enviar_confirmacion(aprobada).status_code, 200)
        self.intento.refresh_from_db()
        self.assertEqual(self.intento.status, PaymentAttempt.Status.APPROVED)
        self.assertEqual(PayUTransaction.objects.count(), 2)
        self.assertEqual(Subscription.objects.count(), 1)

    def test_confirmacion_no_registra_datos_de_tarjeta_o_payload(self):
        datos = self.payload_firmado()
        marcador = datos["cc_number"]

        with self.assertLogs("consultas.payments_views", level="INFO") as registros:
            respuesta = self.enviar_confirmacion(datos)

        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn(marcador, "\n".join(registros.output))
        self.assertNotIn("api-key-confirmacion-sintetica", "\n".join(registros.output))
        self.assertFalse(
            any(marcador in str(valor) for valor in PayUTransaction.objects.values())
        )

    @override_settings(PAYU_CONFIRMATION_SECRET="", PAYU_API_KEY="")
    def test_sin_secreto_ni_api_key_la_confirmacion_falla_cerrada(self):
        respuesta = self.enviar_confirmacion(self.payload_firmado())

        self.assertEqual(respuesta.status_code, 503)
        self.assertEqual(PayUTransaction.objects.count(), 0)
        self.assertEqual(Subscription.objects.count(), 0)
