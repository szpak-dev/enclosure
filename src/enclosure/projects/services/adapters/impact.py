from dataclasses import dataclass

from wireup import injectable

from ....records.services.records.impact import RecordImpact
from ....security.services.actors import Actor
from ....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview
from ..contracts.impact import GuidanceImpactService


@injectable(as_type=RecordImpact)
@dataclass(frozen=True)
class ProjectRecordImpact(RecordImpact):
    guidance: GuidanceImpactService

    def record(self, record_id: str) -> GuidanceImpact:
        return self.guidance.record(record_id)

    def preview(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        return self.guidance.preview(actor, change, impact)

    def authorize(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        self.guidance.authorize(actor, change, impact, receipt)
