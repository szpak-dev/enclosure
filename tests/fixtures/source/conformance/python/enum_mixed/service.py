from typing import Literal
from enum import StrEnum


class ExampleState(StrEnum):
    READY = "ready"


class OtherState(StrEnum):
    READY = "ready"


class ExampleService:
    value: Literal[ExampleState.READY, OtherState.READY]

    def execute(self, request: str) -> str:
        return request
