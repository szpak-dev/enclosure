from collections.abc import Mapping


class ExampleService:
    value: Mapping[str, ExampleUnknown]

    def execute(self, request: str) -> str:
        return request
