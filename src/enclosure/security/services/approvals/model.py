from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum, StrEnum

from pydantic import BaseModel, ConfigDict


class ApprovalDecisionKind(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


class ApprovalState(StrEnum):
    PENDING = "pending"
    EXPIRED = "expired"
    CONSUMED = "consumed"


class ApprovalScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    actor_id: str
    actor_kind: str
    operation_id: str
    target: str
    payload_digest: str


class ApprovalRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: str
    expires_at: datetime


class ApprovalView(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    actor_id: str
    actor_kind: str
    operation_id: str
    target: str
    payload_digest: str
    correlation_id: str
    requested_at: datetime
    expires_at: datetime
    state: ApprovalState | ApprovalDecisionKind


class ApprovalAccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    request: ApprovalView
    can_decide: bool


class AssignedReview(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    request: ApprovalView
    guidance: bool


class ApprovalLimit(IntEnum):
    PAGE = 25


class ApprovalStart(StrEnum):
    FIRST = ""


@dataclass(frozen=True)
class AfterApproval:
    request_id: str


@dataclass(frozen=True)
class PendingApproval:
    id: str
    actor_id: str
    actor_kind: str
    operation_id: str
    target: str
    requested_at: datetime
    expires_at: datetime
    browser: str


@dataclass(frozen=True)
class PendingApprovalPage:
    items: tuple[PendingApproval, ...]
    has_more: bool
    next_cursor: str
