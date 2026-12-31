from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum

from pydantic.dataclasses import dataclass as validated_dataclass

from .variants import VariantTag


class SessionKind(StrEnum):
    ANONYMOUS = "anonymous"
    AUTHENTICATED = "authenticated"


@validated_dataclass(frozen=True)
class AnonymousSession:
    kind: SessionKind = VariantTag(SessionKind.ANONYMOUS).defaulted("Identifies the SessionKind variant.")


@validated_dataclass(frozen=True)
class AuthenticatedSession:
    user_id: str
    username: str
    can_approve: bool
    kind: SessionKind = VariantTag(SessionKind.AUTHENTICATED).defaulted("Identifies the SessionKind variant.")


@dataclass(frozen=True)
class LoginCredentials:
    username: str
    password: str = field(repr=False)


class SessionBackend(ABC):
    @abstractmethod
    def current(self) -> AnonymousSession | AuthenticatedSession:
        raise NotImplementedError

    @abstractmethod
    def authenticate(self, credentials: LoginCredentials) -> AnonymousSession | AuthenticatedSession:
        raise NotImplementedError

    @abstractmethod
    def end(self) -> None:
        raise NotImplementedError
