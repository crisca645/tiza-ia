from pathlib import Path
from datetime import timedelta
import shutil
import subprocess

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


@override_settings(
    SECRET_KEY="django-pagina-consulta-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-pagina-consulta.test",
    AUTH0_CLIENT_ID="auth0-pagina-consulta-id",
    AUTH0_CLIENT_SECRET="auth0-pagina-consulta-secret",
    GEMINI_API_KEY="gemini-pagina-consulta-sintetica",
    GEMINI_MODEL="gemini-pagina-consulta-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="887766",
    PAYU_ACCOUNT_ID="667788",
    PAYU_API_KEY="api-key-pagina-consulta",
    PAYU_CONFIRMATION_SECRET="secreto-pagina-consulta",
    PAYU_RESPONSE_URL="https://tiza-pagina.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-pagina.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasPaginaConsulta(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        usuario = get_user_model().objects.create_user(username="usuario-pagina")
        usuario.set_unusable_password()
        usuario.save(update_fields=["password"])
        usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        self.identidad = ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://auth0.test.local/",
            subject="auth0|usuario-pagina",
            name="Usuario de página",
            institution="Institución sintética",
        )
        plan = Plan.objects.get(slug="basico")
        ahora = timezone.now()
        intento = PaymentAttempt.objects.create(
            user=usuario,
            plan=plan,
            reference_sale="referencia-pagina-consulta",
            expected_amount=plan.price,
            currency=plan.currency,
            status=PaymentAttempt.Status.APPROVED,
            environment=PaymentAttempt.Environment.SANDBOX,
        )
        Subscription.objects.create(
            user=usuario,
            plan=plan,
            payment_attempt=intento,
            starts_at=ahora - timedelta(days=1),
            ends_at=ahora + timedelta(days=29),
            status=Subscription.Status.ACTIVE,
        )
        self.client.force_login(usuario)

    def test_inicio_muestra_formulario_accesible_aviso_y_javascript(self):
        respuesta = self.client.get("/")

        self.assertEqual(respuesta.status_code, 200)
        contenido = respuesta.content.decode("utf-8")
        self.assertIn('<label for="consulta">', contenido)
        self.assertIn('name="consulta"', contenido)
        self.assertContains(respuesta, "No ingreses datos personales")
        self.assertContains(respuesta, "app.js")
        self.assertContains(respuesta, 'action="/logout/"')
        self.assertContains(respuesta, 'href="/cuenta/perfil/"')
        self.assertContains(respuesta, "Cerrar sesión")
        self.assertNotContains(respuesta, "Iniciar sesión")
        self.assertContains(respuesta, 'name="csrfmiddlewaretoken"')

        ruta_javascript = (
            Path(__file__).resolve().parents[1]
            / "static"
            / "consultas"
            / "app.js"
        )
        codigo_javascript = ruta_javascript.read_text(encoding="utf-8")
        self.assertIn("fetch(", codigo_javascript)
        self.assertIn("/api/consultas/", codigo_javascript)

    def test_renderizador_js_formatea_markdown_sin_interpretar_html(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js no está disponible para probar el navegador.")

        ruta_prueba = (
            Path(__file__).resolve().parent
            / "js"
            / "test_app.js"
        )
        resultado = subprocess.run(
            [node, str(ruta_prueba)],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

        self.assertEqual(
            resultado.returncode,
            0,
            msg=f"{resultado.stdout}\n{resultado.stderr}",
        )

    def test_perfil_presenta_nombre_institucion_y_javascript_minimo(self):
        respuesta = self.client.get("/cuenta/perfil/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Usuario de página")
        self.assertContains(respuesta, "Institución sintética")
        self.assertContains(respuesta, 'name="institution"')
        self.assertContains(respuesta, "perfil.js")

        ruta_javascript = (
            Path(__file__).resolve().parents[1]
            / "static"
            / "consultas"
            / "perfil.js"
        )
        codigo_javascript = ruta_javascript.read_text(encoding="utf-8")
        self.assertIn("fetch(", codigo_javascript)
        self.assertIn("/cuenta/perfil/", codigo_javascript)
        self.assertIn("X-CSRFToken", codigo_javascript)
