from collections.abc import Callable


class ExampleService:
    value: Callable[[ExampleFirst, ExampleSecond], str]

    def execute(self, request: str) -> str:
        return request
