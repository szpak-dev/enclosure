from typing import Annotated, NotRequired, TypedDict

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
    detail: str = Field(description="Explanation of the request failure.")


class AuthenticationFailure(ApiError):
    reason_code: str = Field(description="Stable identifier for the authentication failure.")


class AuthorizationFailure(TypedDict):
    detail: Annotated[str, Field(description="Reason the requested operation was denied.")]
    reason_code: Annotated[str, Field(description="Stable identifier for the authorization failure.")]
    execution_id: NotRequired[Annotated[str, Field(description="Identifier linking the denial to its audit history.")]]


class InputIssue(Schema):
    loc: tuple[str | int, ...] = Field(description="Path to the invalid input, including collection indices.")
    msg: str = Field(description="Explanation of the validation failure.")
    type: str = Field(description="Identifier of the failed validation rule.")


class InvalidInput(Schema):
    detail: str | tuple[InputIssue, ...] = Field(description="Input error message or individual field violations.")


class ErrorResponse[T](Schema):
    response: T
