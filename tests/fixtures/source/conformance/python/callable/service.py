from typing import Callable

class ExampleService:
    value: Callable[[str], int]

    def execute(self, request: str) -> str:
        return request
