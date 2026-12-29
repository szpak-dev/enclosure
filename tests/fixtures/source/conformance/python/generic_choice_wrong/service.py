class ExampleService:
    value: list[bool] | list[str]

    def execute(self, request: list[int] | bool) -> bool | list[int]:
        return request
