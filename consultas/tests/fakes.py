from collections.abc import Mapping, Sequence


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
