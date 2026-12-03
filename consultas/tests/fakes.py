from collections.abc import Mapping, Sequence
from urllib.parse import quote

from django.http import HttpRequest, HttpResponseRedirect

from consultas.services.base import (
    Auth0AuthenticationError,
    Auth0CancelledError,
    Auth0StateError,
)


class FakeAIService:
    def __init__(
        self,
        response: str = "Respuesta simulada del servicio de IA.",
        error: Exception | None = None,
        timeout: bool = False,
    ) -> None:
        if error is not None and timeout:
            raise ValueError("Configure un error o un timeout, no ambos.")

        self.response = response
        self.error = error
        self.timeout = timeout
        self.calls: list[list[dict[str, str]]] = []

    def generate(self, messages: Sequence[Mapping[str, str]]) -> str:
        self.calls.append([dict(message) for message in messages])

        if self.timeout:
            raise TimeoutError("Tiempo de espera simulado del servicio de IA.")

        if self.error is not None:
            raise self.error

        return self.response


class FakeAuth0Error(Auth0AuthenticationError):
    pass


class FakeAuth0Cancelled(Auth0CancelledError):
    pass


class FakeAuth0StateError(Auth0StateError):
    pass


class FakeAuth0Service:
    def __init__(
        self,
        identity: Mapping[str, str] | None = None,
        authorization_error: Exception | None = None,
        callback_error: Exception | None = None,
        logout_error: Exception | None = None,
        cancelled: bool = False,
    ) -> None:
        self.identity = dict(
            identity
            or {
                "iss": "https://auth0.test.local/",
                "sub": "auth0|usuario-sintetico",
                "name": "Usuario Sintetico",
            }
        )
        self.authorization_error = authorization_error
        self.callback_error = callback_error
        self.logout_error = logout_error
        self.cancelled = cancelled
        self.calls: list[str] = []
        self.state = "estado-sintetico"
        self.nonce = "nonce-sintetico"

    def authorize_redirect(
        self,
        request: HttpRequest,
        redirect_uri: str,
    ) -> HttpResponseRedirect:
        self.calls.append("authorize_redirect")
        if self.authorization_error is not None:
            raise self.authorization_error

        request.session["fake_oidc_state"] = self.state
        request.session["fake_oidc_nonce"] = self.nonce
        return HttpResponseRedirect(
            "https://auth0.test.local/authorize"
            f"?state={self.state}&nonce={self.nonce}"
            f"&redirect_uri={quote(redirect_uri, safe='')}"
        )

    def authorize_access_token(self, request: HttpRequest) -> dict[str, object]:
        self.calls.append("authorize_access_token")
        if self.cancelled:
            raise FakeAuth0Cancelled("La autenticacion fue cancelada.")
        if self.callback_error is not None:
            raise self.callback_error
        if request.GET.get("state") != self.state:
            raise FakeAuth0StateError("El estado de autenticacion no es valido.")
        if request.session.get("fake_oidc_state") != self.state:
            raise FakeAuth0StateError("El estado de autenticacion no es valido.")

        return {"userinfo": self.identity}

    def logout_url(self, return_to: str) -> str:
        self.calls.append("logout_url")
        if self.logout_error is not None:
            raise self.logout_error
        return (
            "https://auth0.test.local/v2/logout"
            f"?client_id=client-id-sintetico&returnTo={quote(return_to, safe='')}"
        )
