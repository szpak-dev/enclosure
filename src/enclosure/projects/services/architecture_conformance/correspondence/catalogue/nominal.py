from dataclasses import dataclass

from modwire.application import FactCapability
from wireup import injectable

from ......shared.contracts.correspondence import (
    ExactSourceNames,
    NamedSourceTypeSelector,
    NominalCorrespondence,
    NominalRuleReference,
    RuleReference,
    SourceNameSelector,
    SourceTypeSelector,
)
from ..rules.projection.generic import GenericTypeProjectionRule
from .model import CorrespondenceRule, CorrespondenceRuleDefinition, NominalRuleVersion
from .revision import CorrespondenceRevisionService


@injectable
@dataclass(frozen=True)
class NominalRuleFactory:
    revisions: CorrespondenceRevisionService

    def create(self, binding: NominalCorrespondence) -> CorrespondenceRule:
        selector = SourceTypeSelector(
            NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset((binding.source.name,)))))
        )
        definition = CorrespondenceRuleDefinition(
            reference=RuleReference(NominalRuleReference(binding_id=binding.id)),
            version=NominalRuleVersion.CURRENT,
            configuration={"binding": binding.model_dump_json()},
            capabilities=(FactCapability.TYPE_REFERENCES,),
        )
        return CorrespondenceRule(
            revision=self.revisions.rule(definition),
            capabilities=definition.capabilities,
            projection=GenericTypeProjectionRule(selector, binding.universal_identity),
        )
