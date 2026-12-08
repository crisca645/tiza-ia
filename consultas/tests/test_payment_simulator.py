from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from consultas.models import PayUTransaction, PaymentAttempt, Plan, Subscription
from consultas.services.simulador_pago import confirmar_simulacion
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-simulador-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-simulador.test",
    AUTH0_CLIENT_ID="auth0-simulador-id",
    AUTH0_CLIENT_SECRET="auth0-simulador-secret",
    GEMINI_API_KEY="gemini-simulador-sintetica",
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="",
    PAYU_ACCOUNT_ID="",
    PAYU_API_KEY="",
    PAYU_CONFIRMATION_SECRET="",
    PAYU_RESPONSE_URL="",
    PAYU_CONFIRMATION_URL="",
    PAYU_PRODUCTION_URL="",
    PAYMENT_SIMULATOR_ENABLED=True,
)
class PruebasSimuladorPago(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.usuario = get_user_model().objects.create_user(username="sim-usuario")
        self.client.force_login(self.usuario)

    def iniciar(self, slug="basico"):
        respuesta = self.client.post(f"/suscripciones/pagos/iniciar/{slug}/")
        intento = PaymentAttempt.objects.latest("created_at")
        return respuesta, intento

    def test_inicio_redirige_al_simulador_sin_credenciales_payu(self):
        respuesta, intento = self.iniciar()
        self.assertRedirects(
            respuesta,
            f"/suscripciones/pagos/simulador/{intento.reference_sale}/",
        )
        self.assertTrue(intento.reference_sale.startswith("SIM-"))
        self.assertEqual(intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(intento.expected_amount, Plan.objects.get(slug="basico").price)

    def test_pagina_indica_que_es_simulacion(self):
        _, intento = self.iniciar()
        respuesta = self.client.get(
            f"/suscripciones/pagos/simulador/{intento.reference_sale}/"
        )
        self.assertContains(respuesta, "SIMULACIÓN")
        self.assertContains(respuesta, "No se contacta a PayU")

    def test_aprobar_activa_la_suscripcion(self):
        _, intento = self.iniciar()
        respuesta = self.client.post(
            f"/suscripciones/pagos/simulador/{intento.reference_sale}/",
            {"resultado": "aprobar"},
        )
        self.assertEqual(respuesta.status_code, 302)
        intento.refresh_from_db()
        self.assertEqual(intento.status, PaymentAttempt.Status.APPROVED)
        self.assertEqual(Subscription.objects.filter(user=self.usuario).count(), 1)
        self.assertEqual(PayUTransaction.objects.count(), 1)
        retorno = self.client.get(respuesta["Location"])
        self.assertContains(retorno, "Pago simulado")

    def test_rechazar_y_expirar_no_activan_suscripcion(self):
        for resultado, estado in (
            ("rechazar", PaymentAttempt.Status.REJECTED),
            ("expirar", PaymentAttempt.Status.EXPIRED),
        ):
            _, intento = self.iniciar()
            self.client.post(
                f"/suscripciones/pagos/simulador/{intento.reference_sale}/",
                {"resultado": resultado},
            )
            intento.refresh_from_db()
            self.assertEqual(intento.status, estado)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_no_se_puede_simular_dos_veces(self):
        _, intento = self.iniciar()
        url = f"/suscripciones/pagos/simulador/{intento.reference_sale}/"
        self.client.post(url, {"resultado": "aprobar"})
        respuesta = self.client.post(url, {"resultado": "aprobar"})
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(Subscription.objects.count(), 1)

    def test_resultado_invalido_se_rechaza(self):
        _, intento = self.iniciar()
        respuesta = self.client.post(
            f"/suscripciones/pagos/simulador/{intento.reference_sale}/",
            {"resultado": "regalar"},
        )
        self.assertEqual(respuesta.status_code, 400)
        intento.refresh_from_db()
        self.assertEqual(intento.status, PaymentAttempt.Status.PENDING)

    def test_otro_usuario_no_puede_simular_el_intento(self):
        _, intento = self.iniciar()
        otro = get_user_model().objects.create_user(username="sim-otro")
        self.client.force_login(otro)
        respuesta = self.client.post(
            f"/suscripciones/pagos/simulador/{intento.reference_sale}/",
            {"resultado": "aprobar"},
        )
        self.assertEqual(respuesta.status_code, 404)

    def test_intento_real_de_payu_no_se_puede_aprobar_con_el_simulador(self):
        plan = Plan.objects.get(slug="basico")
        real = PaymentAttempt.objects.create(
            user=self.usuario,
            plan=plan,
            reference_sale="TIZA-real-sintetico",
            expected_amount=plan.price,
            currency=plan.currency,
        )
        respuesta = self.client.post(
            f"/suscripciones/pagos/simulador/{real.reference_sale}/",
            {"resultado": "aprobar"},
        )
        self.assertEqual(respuesta.status_code, 404)
        with self.assertRaises(ValueError):
            confirmar_simulacion(real, "aprobar")

    def test_exige_inicio_de_sesion(self):
        _, intento = self.iniciar()
        self.client.logout()
        respuesta = self.client.get(
            f"/suscripciones/pagos/simulador/{intento.reference_sale}/"
        )
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/login/", respuesta["Location"])

    def test_deshabilitado_o_sin_debug_devuelve_404(self):
        _, intento = self.iniciar()
        url = f"/suscripciones/pagos/simulador/{intento.reference_sale}/"
        with override_settings(PAYMENT_SIMULATOR_ENABLED=False):
            self.assertEqual(self.client.get(url).status_code, 404)
        with override_settings(DEBUG=False):
            self.assertEqual(self.client.get(url).status_code, 404)
            with self.assertRaises(ValueError):
                confirmar_simulacion(intento, "aprobar")

    def test_demostracion_publicada_permite_el_simulador_sin_debug(self):
        _, intento = self.iniciar()
        url = f"/suscripciones/pagos/simulador/{intento.reference_sale}/"
        with override_settings(
            DEBUG=False, PAYMENT_SIMULATOR_ALLOW_IN_PRODUCTION=True
        ):
            self.assertEqual(self.client.get(url).status_code, 200)
        with override_settings(
            DEBUG=False, PAYMENT_SIMULATOR_ALLOW_IN_PRODUCTION=False
        ):
            self.assertEqual(self.client.get(url).status_code, 404)
