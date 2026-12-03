from collections.abc import Mapping, Sequence
from typing import Protocol


class AIService(Protocol):
    def generate(self, messages: Sequence[Mapping[str, str]]) -> str:
        ...


class AIServiceError(Exception):
    pass


class AIServiceTimeoutError(AIServiceError):
    pass


class Auth0Service(Protocol):
    def authorize_redirect(self, request, redirect_uri: str):
        ...

    def authorize_access_token(self, request) -> Mapping[str, object]:
        ...

    def logout_url(self, return_to: str) -> str:
        ...


class Auth0ServiceError(Exception):
    pass


class Auth0ConfigurationError(Auth0ServiceError):
    pass


class Auth0AuthenticationError(Auth0ServiceError):
    pass


class Auth0StateError(Auth0ServiceError):
    pass


class Auth0CancelledError(Auth0ServiceError):
    pass


class Auth0ProviderError(Auth0ServiceError):
    pass
