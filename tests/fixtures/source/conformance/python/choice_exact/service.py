class ExampleService:
    value: bool | str

    def execute(self, request: str | bool) -> bool | str:
        return request
