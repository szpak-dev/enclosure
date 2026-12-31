from dataclasses import dataclass, field
from enum import StrEnum


class SessionKind(StrEnum):
    ANONYMOUS = "anonymous"
    AUTHENTICATED = "authenticated"


@dataclass(frozen=True)
class AnonymousSession:
    kind: str = field(init=False, default=SessionKind.ANONYMOUS)


@dataclass(frozen=True)
class AuthenticatedSession:
    user_id: str
    username: str
    can_approve: bool
    kind: str = field(init=False, default=SessionKind.AUTHENTICATED)


@dataclass(frozen=True)
class LoginCredentials:
    username: str
    password: str = field(repr=False)
