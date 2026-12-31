from dataclasses import dataclass, field
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class ActorPermission(StrEnum):
    ALL = "*"
    PERSONAL = "security.personal_session"
    APPROVE = "security.approve_operation"
    MUTATE = "security.invoke_mutation"
    READ = "security.invoke_read"
    DESTRUCTIVE = "security.invoke_destructive"
    AUDIT = "security.view_audit_event"


@dataclass(frozen=True)
class ReviewerPermissions:
    required: frozenset[ActorPermission] = field(
        init=False, default=frozenset({ActorPermission.READ, ActorPermission.APPROVE})
    )


class ActorKind(StrEnum):
    HUMAN = "human"
    SERVICE = "service"


class AuthenticationMethod(StrEnum):
    SESSION = "session"
    BEARER = "bearer"
    TRUSTED_INTERNAL = "trusted_internal"
    LOCAL_DEVELOPMENT = "local_development"


class Actor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    kind: ActorKind
    authentication_method: AuthenticationMethod
    permissions: tuple[str, ...]
    session_id: str

    def is_human_session(self) -> bool:
        return self.kind == ActorKind.HUMAN and self.authentication_method == AuthenticationMethod.SESSION
