from pathlib import Path
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from consultas.models import (
    ExternalIdentity,
    PaymentAttempt,
    Plan,
    Subscription,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
RAIZ_ESTATICOS = RAIZ_PROYECTO / "consultas" / "static" / "consultas"


class PruebasRecursosDeIdentidadVisual(SimpleTestCase):
    def test_hay_una_sola_hoja_de_estilos(self):
        hojas = list(RAIZ_ESTATICOS.rglob("*.css"))

        self.assertEqual(len(hojas), 1)
        self.assertEqual(hojas[0].name, "styles.css")

    def test_hoja_de_estilos_define_la_paleta_y_fuentes_locales(self):
        hoja = RAIZ_ESTATICOS / "styles.css"
        self.assertTrue(hoja.is_file(), "Falta la hoja de estilos local.")
        estilos = hoja.read_text(encoding="utf-8")

        for variable, color in (
            ("--color-bosque", "#0F3028"),
            ("--color-salvia", "#5E8067"),
            ("--color-marfil", "#F4EEDC"),
            ("--color-carbon", "#2E2E2E"),
            ("--color-blanco", "#FFFFFF"),
        ):
            with self.subTest(variable=variable):
                self.assertIn(variable, estilos)
                self.assertIn(color, estilos)

        self.assertIn("@font-face", estilos)
        self.assertIn("fonts/poppins/", estilos)
        self.assertIn("fonts/dm-sans/", estilos)
        self.assertNotIn("fonts.googleapis.com", estilos)
        self.assertNotIn("fonts.gstatic.com", estilos)

    def test_archivos_locales_de_fuentes_incluyen_licencia_ofl(self):
        for familia in ("poppins", "dm-sans"):
            with self.subTest(familia=familia):
                carpeta = RAIZ_ESTATICOS / "fonts" / familia
                self.assertTrue((carpeta / "OFL.txt").is_file())
                archivos_fuente = [
                    *carpeta.glob("*.woff2"),
                    *carpeta.glob("*.ttf"),
                ]
                self.assertTrue(
                    archivos_fuente,
                    f"Falta el archivo local de la fuente {familia}.",
                )


@override_settings(
    SECRET_KEY="django-identidad-visual-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    AUTH0_DOMAIN="auth0-identidad-visual.test",
    AUTH0_CLIENT_ID="auth0-identidad-visual-id",
    AUTH0_CLIENT_SECRET="auth0-identidad-visual-secret",
    GEMINI_API_KEY="gemini-identidad-visual-sintetica",
    GEMINI_MODEL="gemini-identidad-visual-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=20,
    DJANGO_HTTPS_ENABLED=False,
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="776644",
    PAYU_ACCOUNT_ID="446677",
    PAYU_API_KEY="api-key-identidad-visual",
    PAYU_CONFIRMATION_SECRET="secreto-identidad-visual",
    PAYU_RESPONSE_URL="https://tiza-identidad.synthetic.test/retorno/",
    PAYU_CONFIRMATION_URL="https://tiza-identidad.synthetic.test/confirmacion/",
    PAYU_PRODUCTION_URL="",
)
class PruebasPlantillaBase(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        usuario = get_user_model().objects.create_user(
            username="usuario-identidad-visual"
        )
        usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://proveedor-pruebas.invalid/",
            subject="sub-identidad-visual",
            name="Usuario de prueba",
            institution="Institución de prueba",
        )
        plan = Plan.objects.get(slug="basico")
        ahora = timezone.now()
        intento = PaymentAttempt.objects.create(
            user=usuario,
            plan=plan,
            reference_sale="referencia-identidad-visual",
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

    def comprobar_recursos_compartidos(self, ruta):
        respuesta = self.client.get(ruta)

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "consultas/base.html")
        self.assertContains(
            respuesta,
            'href="/static/consultas/styles.css"',
        )
        self.assertContains(
            respuesta,
            'src="/static/consultas/images/tiza_isotipo.svg"',
        )
        self.assertContains(
            respuesta,
            'href="/static/consultas/images/tiza_favicon.svg"',
        )
        self.assertContains(respuesta, 'class="cabecera"')

    def test_consulta_usa_la_base_y_sus_recursos_locales(self):
        self.comprobar_recursos_compartidos("/")

    def test_perfil_usa_la_base_y_sus_recursos_locales(self):
        self.comprobar_recursos_compartidos("/cuenta/perfil/")

    def test_logo_se_encuentra_en_los_archivos_estaticos(self):
        for nombre in ("tiza_isotipo.svg", "tiza_favicon.svg"):
            with self.subTest(nombre=nombre):
                ruta = finders.find(f"consultas/images/{nombre}")

                self.assertIsNotNone(ruta)
                self.assertTrue(Path(ruta).is_file())

    def test_consulta_presenta_area_central_y_panel_de_historial_activo(self):
        respuesta = self.client.get("/")
        contenido = respuesta.content.decode("utf-8")

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'class="distribucion-consulta"')
        self.assertContains(respuesta, 'class="panel-consulta tarjeta"')
        self.assertContains(respuesta, 'class="panel-historial tarjeta"')
        self.assertContains(respuesta, 'id="formulario-consulta"')
        self.assertContains(respuesta, 'id="consulta"')
        self.assertContains(respuesta, "Enviar consulta")
        self.assertContains(respuesta, "No ingreses datos personales")
        self.assertContains(respuesta, 'id="mensajes"')
        self.assertLess(
            contenido.index('class="panel-consulta tarjeta"'),
            contenido.index('class="panel-historial tarjeta"'),
        )

    def test_perfil_presenta_datos_y_acciones_en_una_tarjeta_comun(self):
        respuesta = self.client.get("/cuenta/perfil/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'class="panel-perfil tarjeta"')
        self.assertContains(respuesta, "Usuario de prueba")
        self.assertContains(respuesta, "Institución de prueba")
        self.assertContains(respuesta, 'id="formulario-perfil"')
        self.assertContains(respuesta, 'name="institution"')
        self.assertContains(respuesta, "Guardar perfil")
        self.assertContains(respuesta, 'href="/"')
        self.assertContains(respuesta, 'href="/cuenta/perfil/"')
        self.assertContains(respuesta, "Cerrar sesión")
        self.assertNotContains(respuesta, "Iniciar sesión")
        self.assertContains(respuesta, "perfil.js")

    def test_tarjetas_de_planes_tienen_espaciado_entre_planes(self):
        estilos = (RAIZ_ESTATICOS / "styles.css").read_text(encoding="utf-8")

        self.assertRegex(
            estilos,
            r"\.lista-planes\s*\{[^}]*display:\s*grid;[^}]*gap:\s*1\.25rem;",
        )

    def test_cabecera_muestra_solo_inicio_de_sesion_a_usuarios_anonimos(self):
        contenido = render_to_string(
            "consultas/base.html",
            {"user": AnonymousUser()},
        )

        self.assertIn("Iniciar sesión", contenido)
        self.assertNotIn("Cerrar sesión", contenido)
        self.assertNotIn("Mi perfil", contenido)

    def test_historial_vacio_muestra_un_estado_informativo(self):
        respuesta = self.client.get("/")

        self.assertContains(
            respuesta,
            "Aún no hay mensajes en esta conversación",
        )

    def test_areas_de_estado_estan_expuestas_en_consulta_y_perfil(self):
        consulta = self.client.get("/")
        perfil = self.client.get("/cuenta/perfil/")

        self.assertContains(consulta, 'id="estado"')
        self.assertContains(consulta, 'data-estado="informativo"')
        self.assertContains(perfil, 'id="estado-perfil"')
        self.assertContains(perfil, 'data-estado="informativo"')

    def test_scripts_existentes_asignan_estados_visuales_a_sus_mensajes(self):
        rutas_scripts = (
            RAIZ_ESTATICOS / "app.js",
            RAIZ_ESTATICOS / "perfil.js",
        )
        contenidos = [ruta.read_text(encoding="utf-8") for ruta in rutas_scripts]
        codigo = "\n".join(contenidos)

        self.assertIn("dataset.estado", codigo)
        for estado in ("espera", "espera-prolongada", "exito", "error"):
            with self.subTest(estado=estado):
                self.assertIn(estado, codigo)
