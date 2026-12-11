from collections.abc import Mapping


class ExampleService:
    value: Mapping[str, int]

    def execute(self, request: str) -> str:
        return request
