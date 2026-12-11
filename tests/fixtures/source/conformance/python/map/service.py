class ExampleService:
    value: dict[str, int]

    def execute(self, request: str) -> str:
        return request
