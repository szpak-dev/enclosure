from typing import Literal

class ExampleService:
    value: Literal["example"]

    def execute(self, request: str) -> str:
        return request
