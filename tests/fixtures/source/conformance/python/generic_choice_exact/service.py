class ExampleService:
    value: list[int] | list[str]

    def execute(self, request: bool | list[str]) -> list[str] | bool:
        return request
