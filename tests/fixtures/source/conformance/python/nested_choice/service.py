from collections.abc import Callable


class ExampleService:
    value: Callable[[str, bool], str | ExampleUnknown]

    def execute(self, request: str) -> str:
        return request
