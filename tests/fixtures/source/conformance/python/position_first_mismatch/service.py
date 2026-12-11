class ExampleService:
    value: str

    def execute(self, request: int, count: int) -> str:
        return str(request)
