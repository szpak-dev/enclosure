from ninja import Schema
from pydantic import ConfigDict


class StrictSchema(Schema):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)


class ApiError(Schema):
    detail: str


class InputIssue(Schema):
    loc: tuple[str | int, ...]
    msg: str
    type: str


class InvalidInput(Schema):
    detail: str | tuple[InputIssue, ...]


class ErrorResponse[T](Schema):
    response: T
