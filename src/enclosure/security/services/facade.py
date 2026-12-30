from dataclasses import dataclass

from wireup import injectable

from ...shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview
from ..operations import ApprovalOperation
from .actors import Actor
from .approvals import ApprovalRequirement, ApprovalView
from .approvals.service import ApprovalService
from .audit.model import AuditEventPage, ExecutionOutcome
from .audit.service import AuditService
from .enforcement import AuthorizationDecision
from .enforcement.service import EnforcementService
from .policies import OperationIntent

__all__ = ["ApprovalOperation", "SecurityService"]


@injectable
@dataclass(frozen=True)
class SecurityService:
    enforcement: EnforcementService
    approvals: ApprovalService
    audit: AuditService

    def authorize(self, actor: Actor, intent: OperationIntent) -> AuthorizationDecision:
        decision = self.enforcement.authorize(actor, intent)
        self.audit.authorization(actor, intent, decision)
        return decision

    def record_outcome(self, actor: Actor, intent: OperationIntent, outcome: ExecutionOutcome) -> None:
        self.audit.execution(actor, intent, outcome)

    def get_approval(self, request_id: str) -> ApprovalView:
        return self.approvals.get(request_id)

    def approve(self, request_id: str, actor: Actor) -> ApprovalView:
        return self.approvals.approve(request_id, actor)

    def reject(self, request_id: str, actor: Actor) -> ApprovalView:
        return self.approvals.reject(request_id, actor)

    def find_audit_events(self, offset: int, limit: int) -> AuditEventPage:
        return self.audit.find(offset, limit)

    def request_review(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> ApprovalRequirement:
        return self.approvals.request_review(actor, change, impact)

    def consume_review(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        self.approvals.consume_review(actor, change, impact, receipt)

    def read_review(self, request_id: str, actor: Actor) -> GuidancePreview:
        return self.approvals.read_review(request_id, actor)

    def approve_review(self, request_id: str, actor: Actor, scope_digest: str) -> ApprovalView:
        return self.approvals.approve_review(request_id, actor, scope_digest)
