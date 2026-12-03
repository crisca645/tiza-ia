from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings

from consultas.models import ExternalIdentity
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-admin-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver", "localhost"],
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    AUTH0_DOMAIN="auth0-admin.test",
    AUTH0_CLIENT_ID="cliente-admin-sintetico",
    AUTH0_CLIENT_SECRET="secreto-admin-sintetico",
    GEMINI_API_KEY="gemini-admin-sintetico",
    GEMINI_MODEL="gemini-admin-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=60,
)
class PruebasAdministracionDeCuentas(CryptoTestSettingsMixin, TestCase):
    def crear_usuario(self, nombre, rol, es_staff=False, activo=True):
        usuario = get_user_model().objects.create_user(
            username=nombre,
            is_staff=es_staff,
            is_active=activo,
        )
        usuario.set_unusable_password()
        usuario.save(update_fields=["password"])
        usuario.groups.add(Group.objects.get(name=rol))
        ExternalIdentity.objects.create(
            user=usuario,
            issuer="https://auth0-admin.test/",
            subject=f"auth0|{nombre}",
            name="Usuario sintético",
            institution="Institución de prueba",
        )
        cliente = Client()
        cliente.force_login(usuario)
        return usuario, cliente

    def test_administrador_activo_gestiona_otras_cuentas(self):
        _, cliente_admin = self.crear_usuario(
            "admin-gestion",
            "administrador",
            es_staff=True,
        )
        usuario, _ = self.crear_usuario("objetivo-gestion", "usuario_suscriptor")

        inicio = cliente_admin.get("/admin/")
        listado = cliente_admin.get("/admin/auth/user/")
        detalle = cliente_admin.get(f"/admin/auth/user/{usuario.pk}/change/")

        self.assertEqual(inicio.status_code, 200)
        self.assertEqual(listado.status_code, 200)
        self.assertEqual(detalle.status_code, 200)
        self.assertNotContains(listado, "Conversation")

    def test_administrador_activa_cuenta_y_asigna_rol_a_otra_persona(self):
        _, cliente_admin = self.crear_usuario(
            "admin-actualiza-rol",
            "administrador",
            es_staff=True,
        )
        objetivo, _ = self.crear_usuario(
            "objetivo-inactivo",
            "usuario_suscriptor",
            activo=False,
        )
        grupo_admin = Group.objects.get(name="administrador")

        respuesta = cliente_admin.post(
            f"/admin/auth/user/{objetivo.pk}/change/",
            {
                "username": objetivo.username,
                "is_active": "on",
                "groups": [grupo_admin.pk],
                "_save": "Guardar",
            },
        )

        objetivo.refresh_from_db()
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(objetivo.is_active)
        self.assertTrue(objetivo.is_staff)
        self.assertTrue(objetivo.groups.filter(name="administrador").exists())
        self.assertFalse(
            objetivo.groups.filter(name="usuario_suscriptor").exists()
        )

    def test_suscriptor_y_staff_sin_rol_administrativo_no_entran_al_admin(self):
        _, cliente_suscriptor = self.crear_usuario(
            "suscriptor-admin",
            "usuario_suscriptor",
        )
        _, cliente_staff = self.crear_usuario(
            "staff-sin-rol-admin",
            "usuario_suscriptor",
            es_staff=True,
        )

        for cliente in (cliente_suscriptor, cliente_staff):
            with self.subTest(cliente=cliente):
                respuesta = cliente.get("/admin/")
                self.assertNotEqual(respuesta.status_code, 200)

    def test_administrador_no_puede_modificar_su_propio_rol(self):
        administrador, cliente = self.crear_usuario(
            "admin-autocambio",
            "administrador",
            es_staff=True,
        )

        respuesta = cliente.post(
            f"/admin/auth/user/{administrador.pk}/change/",
            {
                "username": administrador.username,
                "is_active": "on",
                "groups": [Group.objects.get(name="usuario_suscriptor").pk],
            },
        )

        self.assertEqual(respuesta.status_code, 403)
        administrador.refresh_from_db()
        self.assertTrue(
            administrador.groups.filter(name="administrador").exists()
        )

    def test_no_se_pueden_crear_usuarios_locales_ni_administrar_conversaciones(self):
        _, cliente = self.crear_usuario(
            "admin-sin-altas",
            "administrador",
            es_staff=True,
        )

        alta_usuario = cliente.get("/admin/auth/user/add/")
        admin_conversaciones = cliente.get("/admin/consultas/conversation/")

        self.assertEqual(alta_usuario.status_code, 403)
        self.assertEqual(admin_conversaciones.status_code, 404)

    def test_cambio_de_cuenta_exige_csrf(self):
        administrador, _ = self.crear_usuario(
            "admin-csrf",
            "administrador",
            es_staff=True,
        )
        usuario, _ = self.crear_usuario("objetivo-csrf", "usuario_suscriptor")
        cliente_csrf = Client(enforce_csrf_checks=True)
        cliente_csrf.force_login(administrador)

        ruta = f"/admin/auth/user/{usuario.pk}/change/"
        self.assertEqual(cliente_csrf.get(ruta).status_code, 200)
        respuesta = cliente_csrf.post(ruta, {"is_active": "on"})

        self.assertEqual(respuesta.status_code, 403)
