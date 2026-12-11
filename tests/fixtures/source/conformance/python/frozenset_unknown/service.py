class ExampleService:
    value: frozenset[ExampleUnknown]

    def execute(self, request: str) -> str:
        return request
