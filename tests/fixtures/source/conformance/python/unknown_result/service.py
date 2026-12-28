from collections.abc import Callable


class ExampleService:
    value: Callable[[str, bool], ExampleUnknown]

    def execute(self, request: str) -> str:
        return request
