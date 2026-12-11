from dataclasses import dataclass

from modwire.application import FactCapability
from wireup import injectable

from ......shared.contracts.correspondence import (
    ExactSourceNames,
    MappingFidelity,
    NamedSourceRepresentation,
    NamedSourceTypeSelector,
    NominalCorrespondence,
    NominalRuleReference,
    RoundTripGuarantee,
    RuleReference,
    SourceNameSelector,
    SourceRepresentation,
    SourceTypeSelector,
    TypeArgumentSourceRepresentation,
)
from ..rules.model import ProjectionSupport, RealizationSupport, SupportedProjection, SupportedRealization
from ..rules.projection.generic import GenericTypeProjectionRule
from ..rules.realization.nominal import NominalRealizationRule
from .model import CorrespondenceRule, CorrespondenceRuleDefinition, NominalRuleVersion
from .revision import CorrespondenceRevisionService


@injectable
@dataclass(frozen=True)
class NominalRuleFactory:
    revisions: CorrespondenceRevisionService

    def create(self, binding: NominalCorrespondence, arity: int) -> CorrespondenceRule:
        selector = SourceTypeSelector(
            NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset((binding.source.name,)))))
        )
        source = SourceRepresentation(
            NamedSourceRepresentation(
                name=binding.source.name,
                arguments=tuple(
                    SourceRepresentation(TypeArgumentSourceRepresentation(position=position))
                    for position in range(arity)
                ),
            )
        )
        definition = CorrespondenceRuleDefinition(
            reference=RuleReference(NominalRuleReference(binding_id=binding.id)),
            version=NominalRuleVersion.CURRENT,
            configuration={"binding": binding.model_dump_json()},
            source=source,
            capabilities=(FactCapability.TYPE_REFERENCES,),
            projection_fidelity=MappingFidelity.FACTS_PRESERVED,
            realization_fidelity=MappingFidelity.FACTS_PRESERVED,
            round_trip=RoundTripGuarantee.NOT_GUARANTEED,
        )
        revision = self.revisions.rule(definition)
        return CorrespondenceRule(
            revision=revision,
            capabilities=definition.capabilities,
            projection=ProjectionSupport(
                SupportedProjection(GenericTypeProjectionRule(selector, binding.universal_identity))
            ),
            realization=RealizationSupport(
                SupportedRealization(
                    NominalRealizationRule(source, binding.universal_identity, revision, binding.source)
                )
            ),
            projection_fidelity=definition.projection_fidelity,
            realization_fidelity=definition.realization_fidelity,
            round_trip=definition.round_trip,
        )
