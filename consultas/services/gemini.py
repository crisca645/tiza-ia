from collections.abc import Mapping, Sequence

import requests
from django.conf import settings

from consultas.services.base import AIServiceError, AIServiceTimeoutError


class GeminiService:
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "{model}:generateContent"
    )

    def generate(self, messages: Sequence[Mapping[str, str]]) -> str:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise AIServiceError("Falta configurar la clave del servicio de IA.")

        contents = []
        for message in messages:
            role = message["role"]
            if role not in {"user", "assistant"}:
                raise AIServiceError("El contexto contiene un rol no permitido.")
            contents.append(
                {
                    "role": "model" if role == "assistant" else "user",
                    "parts": [{"text": message["content"]}],
                }
            )

        url = self.endpoint.format(model=settings.GEMINI_MODEL)
        try:
            response = requests.post(
                url,
                json={"contents": contents},
                headers={"x-goog-api-key": api_key},
                timeout=settings.GEMINI_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except requests.Timeout:
            raise AIServiceTimeoutError(
                "El servicio de IA tardó demasiado en responder."
            ) from None
        except requests.RequestException:
            raise AIServiceError(
                "No se pudo completar la solicitud al servicio de IA."
            ) from None

        try:
            data = response.json()
        except (TypeError, ValueError):
            raise AIServiceError(
                "El servicio de IA devolvió una respuesta inválida."
            ) from None

        try:
            parts = data["candidates"][0]["content"]["parts"]
            respuesta = "".join(
                parte["text"]
                for parte in parts
                if isinstance(parte.get("text"), str)
            ).strip()
        except (IndexError, KeyError, TypeError, AttributeError):
            raise AIServiceError(
                "El servicio de IA no devolvió una respuesta utilizable."
            ) from None

        if not respuesta:
            raise AIServiceError(
                "El servicio de IA no devolvió una respuesta utilizable."
            )

        return respuesta
