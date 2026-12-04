import json
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from consultas.models import ExternalIdentity
from consultas.services.base import Auth0AuthenticationError
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin
from consultas.tests.fakes import FakeAuth0Service


@override_settings(
    AUTH0_DOMAIN="auth0.test.local",
    AUTH0_CLIENT_ID="client-id-sintetico",
    AUTH0_CLIENT_SECRET="secreto-sintetico",
    DEBUG=True,
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
)
class PruebasAutenticacionAuth0(CryptoTestSettingsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.fake_auth0 = FakeAuth0Service()
        patcher = patch(
            "consultas.auth_views.get_auth0_service",
            return_value=self.fake_auth0,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def iniciar_sesion_externa(self, cliente=None, siguiente=None):
        cliente = cliente or self.client
        parametros_login = {"next": siguiente} if siguiente is not None else {}
        respuesta_login = cliente.get("/login/", parametros_login)
        parametros = parse_qs(urlparse(respuesta_login["Location"]).query)
        return cliente.get(
            "/callback/",
            {"code": "codigo-sintetico", "state": parametros["state"][0]},
        )

    def test_callback_crea_usuario_sin_password_utilizable_y_con_rol_suscriptor(self):
        respuesta = self.iniciar_sesion_externa()

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta["Location"], "/cuenta/perfil/")
        identidad = ExternalIdentity.objects.get(
            issuer="https://auth0.test.local/",
            subject="auth0|usuario-sintetico",
        )
        usuario = identidad.user
        self.assertFalse(usuario.has_usable_password())
        self.assertTrue(usuario.groups.filter(name="usuario_suscriptor").exists())
        self.assertIn("_auth_user_id", self.client.session)

    def test_callback_regresa_a_la_pagina_interna_solicitada(self):
        respuesta = self.iniciar_sesion_externa(siguiente="/suscripciones/")

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta["Location"], "/suscripciones/")

    def test_callback_rechaza_destino_externo(self):
        respuesta = self.iniciar_sesion_externa(
            siguiente="https://destino-malicioso.synthetic.test/",
        )

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta["Location"], "/cuenta/perfil/")
        self.assertNotIn(
            "destino-malicioso.synthetic.test",
            respuesta["Location"],
        )

    def test_callback_guarda_correo_de_auth0_en_identidad_protegida(self):
        self.fake_auth0.identity["email"] = "comprador-auth0@example.test"

        respuesta = self.iniciar_sesion_externa()

        self.assertEqual(respuesta.status_code, 302)
        identidad = ExternalIdentity.objects.get()
        self.assertEqual(identidad.email, "comprador-auth0@example.test")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT email FROM consultas_externalidentity WHERE id = %s",
                [identidad.pk],
            )
            correo_almacenado = cursor.fetchone()[0]
        self.assertNotEqual(correo_almacenado, "comprador-auth0@example.test")
        self.assertNotIn("comprador-auth0@example.test", correo_almacenado)

    def test_callback_actualiza_correo_en_cada_inicio_y_no_inventa_si_falta(self):
        self.fake_auth0.identity["email"] = "correo-anterior@example.test"
        self.iniciar_sesion_externa()
        self.client.logout()

        self.fake_auth0.identity["email"] = "correo-actual@example.test"
        self.iniciar_sesion_externa()
        identidad = ExternalIdentity.objects.get()
        self.assertEqual(identidad.email, "correo-actual@example.test")
        self.client.logout()

        self.fake_auth0.identity.pop("email")
        respuesta = self.iniciar_sesion_externa()

        self.assertEqual(respuesta.status_code, 302)
        identidad.refresh_from_db()
        self.assertEqual(identidad.email, "")

    def test_callback_no_inventa_correo_si_auth0_no_lo_entrega(self):
        respuesta = self.iniciar_sesion_externa()

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(ExternalIdentity.objects.get().email, "")

    def test_reutiliza_identidad_existente_en_vez_de_duplicar_usuario(self):
        primera_respuesta = self.iniciar_sesion_externa()
        usuario_id = self.client.session["_auth_user_id"]
        self.client.post("/logout/")

        segunda_respuesta = self.iniciar_sesion_externa()

        self.assertEqual(primera_respuesta.status_code, 302)
        self.assertEqual(segunda_respuesta.status_code, 302)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(ExternalIdentity.objects.count(), 1)
        self.assertEqual(
            ExternalIdentity.objects.get().user_id,
            int(usuario_id),
        )

    def test_state_invalido_no_crea_sesion(self):
        login = self.client.get("/login/")
        respuesta = self.client.get(
            "/callback/",
            {"code": "codigo-sintetico", "state": "estado-incorrecto"},
        )

        self.assertEqual(login.status_code, 302)
        self.assertEqual(respuesta.status_code, 400)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_cancelacion_del_proveedor_no_crea_sesion(self):
        self.fake_auth0.cancelled = True
        login = self.client.get("/login/")
        parametros = parse_qs(urlparse(login["Location"]).query)

        respuesta = self.client.get(
            "/callback/",
            {"code": "codigo-sintetico", "state": parametros["state"][0]},
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_error_de_proveedor_no_expone_tokens_claims_ni_mensaje_crudo(self):
        marcador_sensible = "token-claims-secreto-sintetico"
        self.fake_auth0.callback_error = Auth0AuthenticationError(marcador_sensible)
        login = self.client.get("/login/")
        parametros = parse_qs(urlparse(login["Location"]).query)

        with self.assertLogs("consultas.auth_views", level="WARNING") as registros:
            respuesta = self.client.get(
                "/callback/",
                {"code": "codigo-sintetico", "state": parametros["state"][0]},
            )

        self.assertEqual(respuesta.status_code, 401)
        self.assertNotIn(marcador_sensible, respuesta.content.decode("utf-8"))
        self.assertNotIn(marcador_sensible, "\n".join(registros.output))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_termina_la_sesion_local(self):
        self.iniciar_sesion_externa()

        respuesta = self.client.post("/logout/")

        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta["Location"].startswith("https://auth0.test.local/"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requiere_csrf(self):
        cliente_csrf = Client(enforce_csrf_checks=True)
        self.iniciar_sesion_externa(cliente=cliente_csrf)

        respuesta = cliente_csrf.post("/logout/")

        self.assertEqual(respuesta.status_code, 403)
        self.assertIn("_auth_user_id", cliente_csrf.session)

    def test_perfil_guarda_institucion_de_la_cuenta_autenticada(self):
        self.iniciar_sesion_externa()

        respuesta = self.client.post(
            "/cuenta/perfil/",
            data=json.dumps({"institution": "Institución de prueba"}),
            content_type="application/json",
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json(), {"ok": True})
        identidad = ExternalIdentity.objects.get()
        self.assertEqual(identidad.institution, "Institución de prueba")


class PruebasMigracionDeIdentidad(CryptoTestSettingsMixin, TransactionTestCase):
    migrate_from = ("consultas", "0001_initial")
    migrate_to = ("consultas", "0002_user_ownership")

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_conversaciones_anteriores_quedan_sin_dueno_y_conservan_session_key(self):
        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_from])
        aplicaciones_anteriores = executor.loader.project_state(
            [self.migrate_from]
        ).apps
        conversacion_antigua = aplicaciones_anteriores.get_model(
            "consultas",
            "Conversation",
        )
        conversacion_antigua.objects.create(
            session_key="sesion-anonima-sintetica",
            expires_at=timezone.now(),
        )

        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_to])
        aplicaciones_nuevas = executor.loader.project_state([self.migrate_to]).apps
        conversacion_nueva = aplicaciones_nuevas.get_model(
            "consultas",
            "Conversation",
        ).objects.get()

        self.assertIsNone(conversacion_nueva.owner_id)
        self.assertEqual(
            conversacion_nueva.session_key,
            "sesion-anonima-sintetica",
        )
