from typing import Annotated


class ExampleService:
    value: str | bool | int

    def execute(self, request: Annotated[int | bool | str, "example"]) -> str | bool | int:
        return request
