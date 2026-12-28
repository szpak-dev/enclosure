from collections.abc import Callable


class ExampleService:
    value: Callable[[bool, str], str]

    def execute(self, request: str) -> str:
        return request
