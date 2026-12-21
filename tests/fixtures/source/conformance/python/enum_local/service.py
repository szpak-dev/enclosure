from typing import Literal
from enum import StrEnum, member
from example_dependency import ExternalState


class ExampleState(StrEnum):
    READY = member(ExternalState.READY)
    PENDING = member(ExternalState.PENDING)


class ExampleService:
    value: Literal[ExampleState.READY, ExampleState.PENDING]

    def execute(self, request: str) -> str:
        return request
