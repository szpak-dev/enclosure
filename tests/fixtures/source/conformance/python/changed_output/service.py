from collections.abc import Callable


class ExampleService:
    value: Callable[[str, bool], bool]

    def execute(self, request: str) -> str:
        return request
