from datetime import datetime

from ninja import Field, Schema

from ...shared.contracts.guidance import GuidancePreview
from ...shared.contracts.session import AnonymousSession, AuthenticatedSession
from ...shared.schemas import ApiError


class LoginLockout(ApiError):
    reason_code: str = Field(..., description="Stable machine-readable reason for login throttling.")


class SessionStatus(Schema):
    session: AnonymousSession | AuthenticatedSession = Field(
        description="Anonymous or signed-in state of the current browser session."
    )


class Login(Schema):
    username: str = Field(min_length=1, max_length=150, description="Account name.")
    password: str = Field(min_length=1, max_length=4096, repr=False, description="Account password.")


class ApprovalRequest(Schema):
    id: str = Field(..., description="Approval request identifier.")
    actor_id: str = Field(..., description="Identifier of the actor requesting execution.")
    actor_kind: str = Field(..., description="Kind of actor requesting execution.")
    operation_id: str = Field(..., description="Stable method and route operation identity.")
    target: str = Field(..., description="Exact resource target covered by the request.")
    payload_digest: str = Field(..., description="SHA-256 digest of the exact request payload.")
    correlation_id: str = Field(..., description="Correlation identifier assigned to the request.")
    requested_at: datetime = Field(..., description="Time at which approval was requested.")
    expires_at: datetime = Field(..., description="Time after which approval cannot be consumed.")
    state: str = Field(..., description="Current pending, approved, rejected, expired or consumed state.")


class GuidanceDecision(GuidancePreview):
    request: ApprovalRequest = Field(description="Request covering the proposed changes and affected projects.")
    can_decide: bool = Field(description="Whether this reviewer can decide the proposed changes now.")
    scope_digest: str = Field(description="Exact change and audience confirmed by the signed-in reviewer.")


class ApprovalInspection(ApprovalRequest):
    can_decide: bool = Field(description="Whether this reviewer can decide the request now.")


class AuditEvent(Schema):
    id: str = Field(..., description="Immutable audit-event identifier.")
    execution_id: str = Field(..., description="Identifier shared by authorization and execution events.")
    actor_id: str = Field(..., description="Identifier of the actor invoking the operation.")
    actor_kind: str = Field(..., description="Kind of actor invoking the operation.")
    operation_id: str = Field(..., description="Stable method and route operation identity.")
    target: str = Field(..., description="Exact resource target of the operation.")
    payload_digest: str = Field(..., description="SHA-256 digest of the request payload.")
    phase: str = Field(..., description="Authorization, execution, or approval audit phase.")
    decision: str = Field(..., description="Authorization decision recorded for the operation.")
    outcome: str = Field(..., description="Execution outcome recorded for the operation.")
    reason_code: str = Field(..., description="Stable machine-readable reason for the event.")
    correlation_id: str = Field(..., description="Correlation identifier assigned to the operation.")
    safe_metadata: dict[str, str] = Field(..., description="Redacted non-secret diagnostic metadata.")
    occurred_at: datetime = Field(..., description="Time at which the event occurred.")


class AuditEventPage(Schema):
    items: tuple[AuditEvent, ...] = Field(..., description="Audit events in this page.")
    next_offset: int = Field(..., description="Offset of the next page.")
    limit: int = Field(..., description="Maximum audit events requested for this page.")
    has_more: bool = Field(..., description="Whether another page of audit events exists.")


class FindAuditEvents(Schema):
    offset: int = Field(0, ge=0, description="Zero-based audit-event offset.")
    limit: int = Field(25, ge=1, le=100, description="Maximum audit events returned by the page.")


class ConfirmReview(Schema):
    scope_digest: str = Field(pattern=r"^[a-f0-9]{64}$", description="Exact reviewed request payload digest.")
