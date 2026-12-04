class ExampleService:
    value: int

    def execute(self, request: str) -> ExampleUnknown:
        return request
