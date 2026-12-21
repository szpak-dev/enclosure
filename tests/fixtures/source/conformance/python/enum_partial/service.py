from typing import Literal
from enum import StrEnum


class ExampleState(StrEnum):
    READY = "ready"


class ExampleService:
    value: Literal[ExampleState.READY, "pending"]

    def execute(self, request: str) -> str:
        return request
