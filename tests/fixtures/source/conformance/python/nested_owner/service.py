class ExampleOuter:
    class ExampleService:
        value: str

        def execute(self, request: str) -> str:
            return request


class ExampleService:
    value: int

    def execute(self, request: int) -> int:
        return request
