from enum import StrEnum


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
    BROWSER = "Browser only"


class SessionHeader(StrEnum):
    USER = "X-Session-User"
    FETCH_MODE = "Sec-Fetch-Mode"
    AUTHORIZATION = "Authorization"
