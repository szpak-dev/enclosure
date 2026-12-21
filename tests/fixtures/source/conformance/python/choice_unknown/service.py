from typing import Annotated


class ExampleService:
    value: str | Unknown

    def execute(self, request: Annotated[Unknown | str, "example"]) -> str | Unknown:
        return request
