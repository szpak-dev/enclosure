class ExampleService:
    value: dict[int, str]

    def execute(self, request: str) -> str:
        return request
