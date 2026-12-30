from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.actor import Actor
from .....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview
from .....shared.contracts.review import GuidanceReview
from ...contracts.impact import GuidanceImpactService
from ..outbound.approval_adapter import ApprovalAdapter


@injectable(as_type=GuidanceReview)
@dataclass(frozen=True)
class GuidanceReviewAdapter(GuidanceReview):
    guidance: GuidanceImpactService
    approvals: ApprovalAdapter

    def lock(self) -> None:
        self.guidance.lock()

    def impact(self, targets: tuple[str, ...]) -> GuidanceImpact:
        return self.guidance.records(targets)

    def preview(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        return self.approvals.preview(actor, change, impact)

    def authorize(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        self.approvals.authorize(actor, change, impact, receipt)
