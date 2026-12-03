import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings

from consultas.models import ExternalIdentity
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin
from consultas.tests.fakes import FakeAIService


@override_settings(
    SECRET_KEY="django-permisos-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver", "localhost"],
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    AUTH0_DOMAIN="auth0-permisos.test",
    AUTH0_CLIENT_ID="cliente-permisos-sintetico",
    AUTH0_CLIENT_SECRET="secreto-permisos-sintetico",
    GEMINI_API_KEY="gemini-permisos-sintetico",
    GEMINI_MODEL="gemini-permisos-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=60,
)
class PruebasPermisosPorRol(CryptoTestSettingsMixin, TestCase):
    def crear_usuario(self, nombre, rol=None, activo=True, es_staff=False):
        usuario = get_user_model().objects.create_user(
            username=nombre,
            is_active=activo,
            is_staff=es_staff,
        )
        usuario.set_unusable_password()
        usuario.save(update_fields=["password"])
        if rol is not None:
            usuario.groups.add(Group.objects.get(name=rol))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://auth0-permisos.test/",
            subject=f"auth0|{nombre}",
            name="Usuario sintético",
            institution="Institución de prueba",
        )
        cliente = Client()
        cliente.force_login(usuario)
        return usuario, cliente

    def enviar_consulta(self, cliente):
        return cliente.post(
            "/api/consultas/",
            data=json.dumps({"consulta": "Consulta de prueba"}),
            content_type="application/json",
        )

    def test_suscriptor_puede_consultar_pero_no_gestionar_cuentas(self):
        suscriptor, cliente = self.crear_usuario(
            "suscriptor-permisos",
            rol="usuario_suscriptor",
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar_consulta(cliente)

        self.assertTrue(suscriptor.has_perm("consultas.use_consultas"))
        self.assertFalse(suscriptor.has_perm("consultas.manage_accounts"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(servicio.calls), 1)

    def test_administrador_tiene_permisos_de_consulta_y_gestion(self):
        administrador, cliente = self.crear_usuario(
            "administrador-permisos",
            rol="administrador",
            es_staff=True,
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar_consulta(cliente)

        self.assertTrue(administrador.has_perm("consultas.use_consultas"))
        self.assertTrue(administrador.has_perm("consultas.manage_accounts"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(servicio.calls), 1)

    def test_cuenta_sin_rol_no_consulta_ni_invoca_gemini(self):
        _, cliente = self.crear_usuario("sin-rol-permisos")
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar_consulta(cliente)

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(servicio.calls, [])

    def test_cuenta_inactiva_no_consulta_ni_invoca_gemini(self):
        _, cliente = self.crear_usuario(
            "inactivo-permisos",
            rol="usuario_suscriptor",
            activo=False,
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            respuesta = self.enviar_consulta(cliente)

        self.assertIn(respuesta.status_code, {401, 403})
        self.assertEqual(servicio.calls, [])

    def test_revocacion_de_rol_aplica_en_la_solicitud_siguiente(self):
        suscriptor, cliente = self.crear_usuario(
            "revocado-permisos",
            rol="usuario_suscriptor",
        )
        servicio = FakeAIService()

        with patch("consultas.views.get_ai_service", return_value=servicio):
            primera = self.enviar_consulta(cliente)
            suscriptor.groups.remove(
                Group.objects.get(name="usuario_suscriptor")
            )
            segunda = self.enviar_consulta(cliente)

        self.assertEqual(primera.status_code, 200)
        self.assertEqual(segunda.status_code, 403)
        self.assertEqual(len(servicio.calls), 1)
