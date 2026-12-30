from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.actor import Actor
from .....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview
from ...facade import SecurityService


@injectable
@dataclass(frozen=True)
class GuidanceApprovalAdapter:
    security: SecurityService

    def request(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        request = self.security.request_review(actor, change, impact)
        return self.security.read_review(request.request_id, actor)

    def consume(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        self.security.consume_review(actor, change, impact, receipt)
