from collections.abc import Mapping, Sequence
from typing import Protocol


class AIService(Protocol):
    def generate(self, messages: Sequence[Mapping[str, str]]) -> str:
        ...


class AIServiceError(Exception):
    pass


class AIServiceTimeoutError(AIServiceError):
    pass
