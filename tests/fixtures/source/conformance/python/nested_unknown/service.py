class ExampleService:
    value: dict[str, list[ExampleUnknown]]

    def execute(self, request: str) -> str:
        return request
