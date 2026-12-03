from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase

from consultas.models import ExternalIdentity
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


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
