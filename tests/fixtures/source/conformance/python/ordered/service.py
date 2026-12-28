from collections.abc import Callable


class ExampleService:
    value: Callable[[str, bool], str]

    def execute(self, request: str) -> str:
        return request
