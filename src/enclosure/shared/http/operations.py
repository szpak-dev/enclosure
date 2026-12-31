from collections.abc import Callable
from enum import StrEnum
from http import HTTPStatus

from ninja.operation import Operation
from ninja.utils import contribute_operation_callback

from ..schemas import ApiError, ErrorResponse, InvalidInput


class SessionOperation(StrEnum):
    CURRENT = "get_session"
    LOGIN = "login"
    LOGOUT = "logout"


class InboxOperation(StrEnum):
    SUMMARY = "get_notification_summary"
    FIND = "find_notifications"
    GET = "get_notification"
    READ = "mark_notification_read"
    UNREAD = "mark_notification_unread"
    READ_ALL = "mark_all_notifications_read"


class ApprovalOperation(StrEnum):
    REQUEST = "get_approval_request"
    READ = "get_guidance_review"
    APPROVE = "approve_operation"
    REJECT = "reject_operation"
    CONFIRM = "approve_guidance_review"


class OperationAudience(StrEnum):
    BROWSER = "x-browser-only"

    def mark[**P, R](self, view: Callable[P, R]) -> Callable[P, R]:
        contribute_operation_callback(view, self.declare)
        return view

    def declare(self, operation: Operation) -> None:
        if operation.openapi_extra is None:
            operation.openapi_extra = {}
        operation.openapi_extra[self.value] = True
        operation.response_models.setdefault(HTTPStatus.UNAUTHORIZED, ErrorResponse[ApiError])
        operation.response_models.setdefault(HTTPStatus.FORBIDDEN, ErrorResponse[ApiError])
        if operation.models:
            operation.response_models.setdefault(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorResponse[InvalidInput])


class SessionHeader(StrEnum):
    RETRY_AFTER = "Retry-After"
    CSRF_REFRESH = "X-CSRF-Refresh"
    USER = "X-Session-User"
    FETCH_MODE = "Sec-Fetch-Mode"
    AUTHORIZATION = "Authorization"
