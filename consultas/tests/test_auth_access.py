import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase

from consultas.models import ExternalIdentity
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin
from consultas.tests.fakes import FakeAIService


class PruebasAccesoProtegido(CryptoTestSettingsMixin, TestCase):
    def crear_usuario(self, nombre, activo=True, con_permiso=True, institucion="Escuela"):
        usuario = get_user_model().objects.create_user(
            username=nombre,
            is_active=activo,
        )
        usuario.set_unusable_password()
        usuario.save(update_fields=["password"])
        if con_permiso:
            usuario.groups.add(Group.objects.get(name="usuario_suscriptor"))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://auth0.test.local/",
            subject=f"auth0|{nombre}",
            name="Usuario sintético",
            institution=institucion,
        )
        cliente = Client()
        cliente.force_login(usuario)
        return cliente

    def test_usuario_anonimo_ve_portada_con_enlace_al_login(self):
        respuesta = self.client.get("/")

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "consultas/portada.html")
        self.assertContains(respuesta, 'href="/login/"')
        self.assertNotContains(respuesta, 'id="formulario-consulta"')

    def test_api_anonima_devuelve_401_sin_invocar_ia_ni_reflejar_consulta(self):
        consulta_sensible_sintetica = "consulta-privada-no-procesar"
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.client.post(
                "/api/consultas/",
                data=json.dumps({"consulta": consulta_sensible_sintetica}),
                content_type="application/json",
            )

        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta.json()["error"], "autenticacion_requerida")
        self.assertNotIn(
            consulta_sensible_sintetica,
            respuesta.content.decode("utf-8"),
        )
        self.assertEqual(servicio.calls, [])

    def test_cuenta_inactiva_no_conserva_acceso_ni_invoca_ia(self):
        cliente = self.crear_usuario("cuenta-inactiva", activo=False)
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = cliente.post(
                "/api/consultas/",
                data=json.dumps({"consulta": "Consulta sintética"}),
                content_type="application/json",
            )

        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(servicio.calls, [])

    def test_cuenta_sin_permiso_recibe_403_antes_de_invocar_ia(self):
        cliente = self.crear_usuario("cuenta-sin-rol", con_permiso=False)
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = cliente.post(
                "/api/consultas/",
                data=json.dumps({"consulta": "Consulta sintética"}),
                content_type="application/json",
            )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(servicio.calls, [])

    def test_perfil_incompleto_recibe_403_antes_de_invocar_ia(self):
        cliente = self.crear_usuario(
            "perfil-incompleto",
            institucion="",
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = cliente.post(
                "/api/consultas/",
                data=json.dumps({"consulta": "Consulta sintética"}),
                content_type="application/json",
            )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(servicio.calls, [])
