import time
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from joserfc import jwt
from joserfc.jwk import generate_key
from django.test import RequestFactory, SimpleTestCase, override_settings

from consultas.services.base import Auth0AuthenticationError, Auth0StateError
from consultas.services.auth0 import Auth0OIDCService


@override_settings(
    AUTH0_DOMAIN="auth0.test.local",
    AUTH0_CLIENT_ID="client-id-sintetico",
    AUTH0_CLIENT_SECRET="secreto-sintetico",
)
class PruebasServicioAuth0(SimpleTestCase):
    issuer = "https://auth0.test.local/"
    client_id = "client-id-sintetico"

    def setUp(self):
        self.clave_privada = generate_key(
            "RSA",
            2048,
            parameters={"kid": "clave-local"},
        )
        self.jwks = {
            "keys": [
                self.clave_privada.as_dict(is_private=False),
            ]
        }
        self.factory = RequestFactory()

    def crear_sesion(self, ruta):
        solicitud = self.factory.get(ruta)
        solicitud.session = {}
        return solicitud

    def crear_token(self, nonce, cambios=None, clave=None):
        ahora = int(time.time())
        claims = {
            "iss": self.issuer,
            "aud": self.client_id,
            "sub": "auth0|usuario-sintetico",
            "iat": ahora,
            "exp": ahora + 300,
            "nonce": nonce,
            "name": "Usuario Sintetico",
        }
        claims.update(cambios or {})
        firmante = clave or self.clave_privada
        token = jwt.encode(
            {"alg": "RS256", "kid": "clave-local"},
            claims,
            firmante,
        )
        return token

    def iniciar_flujo(self):
        servicio = Auth0OIDCService()
        metadata = {
            "issuer": self.issuer,
            "authorization_endpoint": "https://auth0.test.local/authorize",
            "token_endpoint": "https://auth0.test.local/oauth/token",
            "jwks_uri": "https://auth0.test.local/.well-known/jwks.json",
            "jwks": self.jwks,
            "id_token_signing_alg_values_supported": ["RS256"],
        }
        parche_metadata = patch.object(
            servicio.client,
            "load_server_metadata",
            return_value=metadata,
        )
        parche_metadata.start()
        self.addCleanup(parche_metadata.stop)
        solicitud_login = self.crear_sesion("/login/")
        redireccion = servicio.authorize_redirect(
            solicitud_login,
            "http://127.0.0.1:8000/callback/",
        )
        parametros = parse_qs(urlparse(redireccion["Location"]).query)
        solicitud_callback = self.factory.get(
            "/callback/",
            {"code": "codigo-sintetico", "state": parametros["state"][0]},
        )
        solicitud_callback.session = solicitud_login.session
        return servicio, solicitud_callback, parametros["state"][0]

    def completar_callback(self, cambios=None, state=None, clave=None):
        servicio, solicitud, estado = self.iniciar_flujo()
        datos_estado = solicitud.session[f"_state_auth0_{estado}"]["data"]
        token = self.crear_token(
            datos_estado["nonce"],
            cambios=cambios,
            clave=clave,
        )
        if state is not None:
            solicitud.GET = solicitud.GET.copy()
            solicitud.GET["state"] = state
        with patch.object(
            servicio.client,
            "fetch_access_token",
            return_value={
                "access_token": "token-sintetico",
                "id_token": token,
            },
        ):
            resultado = servicio.authorize_access_token(solicitud)
        return resultado, estado

    def test_intercambia_codigo_y_valida_firma_issuer_audiencia_expiracion_y_nonce(self):
        resultado, _ = self.completar_callback()

        self.assertEqual(
            resultado["userinfo"]["sub"],
            "auth0|usuario-sintetico",
        )

    def test_rechaza_firma_invalida(self):
        otra_clave = generate_key(
            "RSA",
            2048,
            parameters={"kid": "clave-local"},
        )

        with self.assertRaises(Auth0AuthenticationError):
            self.completar_callback(clave=otra_clave)

    def test_rechaza_issuer_audiencia_expiracion_y_nonce_invalidos(self):
        casos = [
            {"iss": "https://otro-issuer.test/"},
            {"aud": "otra-audiencia"},
            {"exp": int(time.time()) - 1},
            {"nonce": "nonce-incorrecto"},
        ]
        for cambios in casos:
            with self.subTest(cambios=cambios):
                with self.assertRaises(Auth0AuthenticationError):
                    self.completar_callback(cambios=cambios)

    def test_rechaza_state_invalido_antes_de_intercambiar_codigo(self):
        servicio, solicitud, _ = self.iniciar_flujo()
        solicitud.GET = solicitud.GET.copy()
        solicitud.GET["state"] = "estado-incorrecto"
        with patch.object(servicio.client, "fetch_access_token") as intercambio:
            with self.assertRaises(Auth0StateError):
                servicio.authorize_access_token(solicitud)
        intercambio.assert_not_called()
