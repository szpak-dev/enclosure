class ExampleService:
    value: ExampleToken

    def execute(self, request: str) -> ExampleToken:
        return self.value
