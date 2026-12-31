from typing import NotRequired, TypedDict

from ninja import Field, Schema
from pydantic import ConfigDict
from shortuuid import ShortUUID

from .contracts.pagination import CursorStart


class CursorQuery(Schema):
    after: str = Field(
        CursorStart.FIRST,
        pattern=rf"^({CursorStart.FIRST}|[{ShortUUID().get_alphabet()}]{{{ShortUUID().encoded_length()}}})$",
        description="Start at the beginning or continue from the preceding page’s last identifier.",
    )


class StrictSchema(Schema):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)


class ApiError(Schema):
    detail: str


class AuthenticationFailure(ApiError):
    reason_code: str


class AuthorizationFailure(TypedDict):
    detail: str
    reason_code: str
    execution_id: NotRequired[str]


class InputIssue(Schema):
    loc: tuple[str | int, ...]
    msg: str
    type: str


class InvalidInput(Schema):
    detail: str | tuple[InputIssue, ...]


class ErrorResponse[T](Schema):
    response: T
