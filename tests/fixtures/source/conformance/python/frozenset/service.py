class ExampleService:
    value: frozenset[str]

    def execute(self, request: str) -> str:
        return request
