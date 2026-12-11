class ExampleService:
    value: dict[str, list[int]]

    def execute(self, request: str) -> str:
        return request
