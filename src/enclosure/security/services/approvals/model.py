from dataclasses import dataclass, field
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


@dataclass(frozen=True)
class AfterApproval:
    request_id: str


@dataclass(frozen=True)
class PendingApproval:
    id: str = field(metadata={"description": "Approval request identifier."})
    actor_id: str = field(metadata={"description": "Identifier of the requester."})
    actor_kind: str = field(metadata={"description": "Kind of actor that requested the operation."})
    operation_id: str = field(metadata={"description": "Operation awaiting approval."})
    target: str = field(metadata={"description": "Resource affected by the operation."})
    requested_at: datetime = field(metadata={"description": "Time when the request was submitted."})
    expires_at: datetime = field(metadata={"description": "Time when the request expires."})
    browser: str = field(metadata={"description": "Browser link to review this request."})


@dataclass(frozen=True)
class PendingApprovalPage:
    items: tuple[PendingApproval, ...] = field(
        metadata={"description": "Requests assigned to this reviewer, earliest expiry first."}
    )
    first_page: bool = field(metadata={"description": "Whether this is the start of the queue."})
    has_more: bool = field(metadata={"description": "Whether more requests are available."})
    end_cursor: str = field(metadata={"description": "Continuation to use when more requests are available."})
