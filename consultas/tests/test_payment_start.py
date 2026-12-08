import hashlib
import hmac

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from consultas.models import (
    ExternalIdentity,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-inicio-pago-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-inicio.test",
    AUTH0_CLIENT_ID="auth0-inicio-id",
    AUTH0_CLIENT_SECRET="auth0-inicio-secret",
    GEMINI_API_KEY="gemini-inicio-sintetica",
    GEMINI_MODEL="gemini-inicio-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="999888777666",
    PAYU_ACCOUNT_ID="666777",
    PAYU_API_KEY="api-key-inicio-sintetica",
    PAYU_CONFIRMATION_SECRET="",
    PAYU_RESPONSE_URL="https://tiza-inicio.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-inicio.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasInicioPago(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.usuario = get_user_model().objects.create_user(
            username="usuario-inicio-pago",
        )
        self.identidad = ExternalIdentity.objects.create(
            user=self.usuario,
            issuer="https://auth0-inicio.test/",
            subject="auth0|usuario-inicio-pago",
            name="Nombre de comprador sintético",
            email="comprador-inicio@example.test",
            institution="Institución sintética",
        )
        self.client.force_login(self.usuario)

    def test_catalogo_muestra_los_dos_planes_y_sus_precios(self):
        respuesta = self.client.get("/suscripciones/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Básico")
        self.assertContains(respuesta, "$20.000")
        self.assertContains(respuesta, "Avanzado")
        self.assertContains(respuesta, "$100.000")

    def test_inicio_usa_catalogo_y_envia_solo_nombre_y_correo_al_checkout(self):
        respuesta = self.client.post(
            "/suscripciones/pagos/iniciar/basico/",
            data={"price": "1.00", "currency": "USD"},
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "consultas/planes.html")
        self.assertEqual(
            respuesta.context["checkout_url"],
            "https://sandbox.checkout.payulatam.com/ppp-web-gateway-payu/",
        )
        campos = respuesta.context["campos"]
        intento = PaymentAttempt.objects.get()
        self.assertEqual(campos["amount"], "20000.00")
        self.assertEqual(campos["currency"], "COP")
        self.assertEqual(campos["test"], "1")
        self.assertEqual(campos["tax"], "0")
        self.assertEqual(campos["taxReturnBase"], "0")
        self.assertEqual(
            campos["responseUrl"],
            "https://tiza-inicio.synthetic.test/retorno/",
        )
        self.assertEqual(
            campos["buyerFullName"],
            "Nombre de comprador sintético",
        )
        self.assertEqual(
            campos["buyerEmail"],
            "comprador-inicio@example.test",
        )
        self.assertEqual(campos["referenceCode"], intento.reference_sale)
        firma = hashlib.sha256(
            (
                "api-key-inicio-sintetica~999888777666~"
                f"{intento.reference_sale}~20000.00~COP"
            ).encode("utf-8")
        ).hexdigest()
        self.assertEqual(campos["signature"], firma)
        self.assertEqual(campos["algorithmSignature"], "SHA256")
        self.assertEqual(intento.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(intento.expected_amount, Plan.objects.get(slug="basico").price)
        self.assertEqual(intento.user, self.usuario)
        self.assertEqual(Subscription.objects.count(), 0)
        self.assertNotContains(respuesta, "api-key-inicio-sintetica")
        self.assertNotContains(respuesta, "payerDocument")
        self.assertNotContains(respuesta, "cc_number")

    def test_plan_avanzado_conserva_su_precio_catalogado(self):
        respuesta = self.client.post(
            "/suscripciones/pagos/iniciar/avanzado/",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.context["campos"]["amount"],
            "100000.00",
        )
        self.assertEqual(
            PaymentAttempt.objects.get().expected_amount,
            Plan.objects.get(slug="avanzado").price,
        )

    def test_respuesta_local_omite_response_url_y_muestra_retorno_manual(self):
        urls_locales = (
            "http://localhost:8000/suscripciones/pagos/retorno/",
            "http://127.0.0.1:8000/suscripciones/pagos/retorno/",
            "http://10.12.0.8:8000/suscripciones/pagos/retorno/",
        )
        for url in urls_locales:
            with self.subTest(url=url), override_settings(PAYU_RESPONSE_URL=url):
                respuesta = self.client.post(
                    "/suscripciones/pagos/iniciar/basico/",
                )

                self.assertEqual(respuesta.status_code, 200)
                self.assertNotIn("responseUrl", respuesta.context["campos"])
                self.assertTrue(respuesta.context["retorno_manual"])
                self.assertContains(
                    respuesta,
                    "Después de pagar, vuelve manualmente a Tiza.ia",
                )
                self.assertContains(
                    respuesta,
                    'href="/suscripciones/"',
                )

    def test_usuario_sin_correo_recibe_error_de_perfil_con_plantilla_base(self):
        self.identidad.email = ""
        self.identidad.save(update_fields=["email"])

        respuesta = self.client.post(
            "/suscripciones/pagos/iniciar/basico/",
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertTemplateUsed(respuesta, "consultas/error_pago.html")
        self.assertTemplateUsed(respuesta, "consultas/base.html")
        self.assertContains(respuesta, "consultas/styles.css", status_code=400)
        self.assertContains(respuesta, "Tiza.ia", status_code=400)
        self.assertContains(
            respuesta,
            "Falta el correo electrónico",
            status_code=400,
        )
        self.assertContains(
            respuesta,
            'href="/cuenta/perfil/"',
            status_code=400,
        )
        self.assertEqual(PaymentAttempt.objects.count(), 0)
        self.assertEqual(Subscription.objects.count(), 0)

    def test_usuario_sin_nombre_recibe_error_especifico_con_plantilla_base(self):
        self.identidad.name = ""
        self.identidad.save(update_fields=["name"])

        respuesta = self.client.post(
            "/suscripciones/pagos/iniciar/basico/",
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertTemplateUsed(respuesta, "consultas/error_pago.html")
        self.assertTemplateUsed(respuesta, "consultas/base.html")
        self.assertContains(
            respuesta,
            "Falta el nombre",
            status_code=400,
        )
        self.assertContains(
            respuesta,
            'href="/cuenta/perfil/"',
            status_code=400,
        )
        self.assertEqual(PaymentAttempt.objects.count(), 0)

    def test_error_de_configuracion_payu_usa_plantilla_y_enlace_a_planes(self):
        with override_settings(PAYU_API_KEY="", PAYU_MERCHANT_ID=""):
            respuesta = self.client.post(
                "/suscripciones/pagos/iniciar/basico/",
            )

        self.assertEqual(respuesta.status_code, 503)
        self.assertTemplateUsed(respuesta, "consultas/error_pago.html")
        self.assertTemplateUsed(respuesta, "consultas/base.html")
        self.assertContains(
            respuesta,
            "Los pagos no están configurados",
            status_code=503,
        )
        self.assertContains(
            respuesta,
            'href="/suscripciones/"',
            status_code=503,
        )
        self.assertEqual(PaymentAttempt.objects.count(), 0)

    def test_usuario_no_autenticado_no_inicia_pago(self):
        self.client.logout()

        respuesta = self.client.post(
            "/suscripciones/pagos/iniciar/basico/",
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(PaymentAttempt.objects.count(), 0)
