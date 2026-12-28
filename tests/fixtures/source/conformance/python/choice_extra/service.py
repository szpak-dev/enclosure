class ExampleService:
    value: str | bool | int

    def execute(self, request: int | bool | str) -> str | bool | int:
        return request
