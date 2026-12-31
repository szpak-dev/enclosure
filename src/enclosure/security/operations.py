from enum import StrEnum


class ReviewAction(StrEnum):
    OPERATION = "operation_requested"
    GUIDANCE = "guidance_requested"


class SecurityOrigin(StrEnum):
    LABEL = "security"
    GUIDANCE_PREFIX = "guidance."


class SessionReason(StrEnum):
    REQUIRED = "session_required"
    ACCOUNT_CHANGED = "account_changed"
    CSRF = "csrf_required"
    LOCKED = "login_locked"
    LOGIN_FAILED = "login_failed"
    PERSONAL = "personal_session"
    INSPECTION = "scoped_inspection"


class AuthenticationBackend(StrEnum):
    PERMISSIONS = "django.contrib.auth.backends.ModelBackend"
