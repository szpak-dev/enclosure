class ExampleService:
    counter = 0
    counter += 1
    value: str

    def execute(self, request: str) -> str:
        return request
