from urllib.parse import urlencode

from authlib.integrations.base_client.errors import MismatchingStateError, OAuthError
from authlib.integrations.django_client import OAuth
from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect
from joserfc.errors import JoseError
from requests.exceptions import RequestException

from consultas.services.base import (
    Auth0AuthenticationError,
    Auth0CancelledError,
    Auth0ConfigurationError,
    Auth0ProviderError,
    Auth0StateError,
)


class Auth0OIDCService:
    def __init__(self):
        self.domain = settings.AUTH0_DOMAIN.removeprefix("https://").rstrip("/")
        if not self.domain or not settings.AUTH0_CLIENT_ID or not settings.AUTH0_CLIENT_SECRET:
            raise Auth0ConfigurationError(
                "La configuración del proveedor de identidad está incompleta."
            )

        self.issuer = f"https://{self.domain}/"
        self.oauth = OAuth()
        self.client = self.oauth.register(
            name="auth0",
            client_id=settings.AUTH0_CLIENT_ID,
            client_secret=settings.AUTH0_CLIENT_SECRET,
            server_metadata_url=(
                f"https://{self.domain}/.well-known/openid-configuration"
            ),
            client_kwargs={"scope": "openid profile email"},
        )

    @property
    def claims_options(self):
        return {
            "iss": {"essential": True, "value": self.issuer},
            "aud": {"essential": True, "value": settings.AUTH0_CLIENT_ID},
            "exp": {"essential": True},
            "nonce": {"essential": True},
        }

    def authorize_redirect(
        self,
        request: HttpRequest,
        redirect_uri: str,
    ) -> HttpResponseRedirect:
        try:
            return self.client.authorize_redirect(request, redirect_uri)
        except (OAuthError, RequestException, RuntimeError) as error:
            raise Auth0ProviderError(
                "No fue posible iniciar la autenticación."
            ) from error

    def authorize_access_token(self, request: HttpRequest) -> dict[str, object]:
        try:
            token = self.client.authorize_access_token(
                request,
                claims_options=self.claims_options,
                leeway=0,
            )
        except MismatchingStateError as error:
            raise Auth0StateError(
                "La respuesta de autenticación no corresponde al inicio de sesión."
            ) from error
        except OAuthError as error:
            if error.error == "access_denied":
                raise Auth0CancelledError(
                    "La autenticación fue cancelada."
                ) from error
            raise Auth0AuthenticationError(
                "No se pudo validar la identidad recibida."
            ) from error
        except (RequestException, RuntimeError) as error:
            raise Auth0ProviderError(
                "El proveedor de identidad no está disponible."
            ) from error
        except JoseError as error:
            raise Auth0AuthenticationError(
                "No se pudo validar la identidad recibida."
            ) from error

        if not isinstance(token, dict) or not token.get("userinfo"):
            raise Auth0AuthenticationError(
                "El proveedor no entregó una identidad válida."
            )
        return token

    def logout_url(self, return_to: str) -> str:
        query = urlencode(
            {
                "client_id": settings.AUTH0_CLIENT_ID,
                "returnTo": return_to,
            }
        )
        return f"https://{self.domain}/v2/logout?{query}"
