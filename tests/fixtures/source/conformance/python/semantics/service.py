@example_decorator
class ExampleService:
    value: str

    def execute(self, request: str) -> str:
        return "example"
