from dataclasses import dataclass

from wireup import injectable

from ..rules.projection.rule import ProjectionRule
from .model import CorrespondenceRule, CorrespondenceRuleDefinition
from .revision import CorrespondenceRevisionService


@injectable
@dataclass(frozen=True)
class CorrespondenceRuleFactory:
    revisions: CorrespondenceRevisionService

    def create(self, definition: CorrespondenceRuleDefinition, projection: ProjectionRule) -> CorrespondenceRule:
        return CorrespondenceRule(
            revision=self.revisions.rule(definition),
            capabilities=definition.capabilities,
            projection=projection,
        )
