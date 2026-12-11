class ExampleService:
    value: str

    def execute(self, request: str) -> str:
        return request

    def inspect(self, item: str) -> bool:
        return True
