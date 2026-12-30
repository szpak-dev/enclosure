from dataclasses import dataclass

from wireup import injectable

from .....security.services.adapter.inbound.guidance_approval_adapter import GuidanceApprovalAdapter
from .....shared.contracts.actor import Actor
from .....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview


@injectable
@dataclass(frozen=True)
class ApprovalAdapter:
    approvals: GuidanceApprovalAdapter

    def preview(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        return self.approvals.request(actor, change, impact)

    def authorize(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        self.approvals.consume(actor, change, impact, receipt)
