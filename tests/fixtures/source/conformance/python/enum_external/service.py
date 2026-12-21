from typing import Literal
from example_dependency import ExampleState


class ExampleService:
    value: Literal[ExampleState.READY]

    def execute(self, request: str) -> str:
        return request
