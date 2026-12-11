class ExampleService:
    value: set[str]

    def execute(self, request: str) -> str:
        return request
