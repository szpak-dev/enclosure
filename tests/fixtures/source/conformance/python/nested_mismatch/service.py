class ExampleService:
    value: dict[str, list[str]]

    def execute(self, request: str) -> str:
        return request
