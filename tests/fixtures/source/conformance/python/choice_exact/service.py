from typing import Annotated


class ExampleService:
    value: bool | str

    def execute(self, request: Annotated[str | bool, "example"]) -> bool | str:
        return request
