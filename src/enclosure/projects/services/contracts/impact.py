from dataclasses import dataclass

from wireup import injectable

from ....security.services.actors import Actor
from ....security.services.facade import SecurityService
from ....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview
from .repository import OperatingContractRepository


@injectable
@dataclass(frozen=True)
class GuidanceImpactService:
    repository: OperatingContractRepository
    security: SecurityService

    def record(self, record_id: str) -> GuidanceImpact:
        return self.repository.impact((record_id,), (), ())

    def publication(self, contract_id: str, record_ids: tuple[str, ...]) -> GuidanceImpact:
        return self.repository.impact(record_ids, (contract_id,), ())

    def binding(self, project_id: str, contract_id: str) -> GuidanceImpact:
        return self.repository.impact((), (contract_id,), (project_id,))

    def preview(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        request = self.security.request_review(actor, change, impact)
        return self.security.read_review(request.request_id, actor)

    def authorize(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        self.security.consume_review(actor, change, impact, receipt)
