from dataclasses import dataclass

from .......shared.contracts.correspondence import CorrespondenceContext, SourceNameReference
from .......shared.contracts.evidence import LanguageObservationScope, ObservationScope
from .......shared.contracts.realization import RealizationRequirementReference, RealizationResult
from .......shared.contracts.universal import TypeReference
from .resolver import TypeRealizationResolver
from .structural import StructuralRealizationRule


@dataclass(frozen=True)
class NominalRealizationRule(StructuralRealizationRule):
    site: SourceNameReference

    def plan_type(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
        resolver: TypeRealizationResolver,
    ) -> RealizationResult:
        coordinate = requirement.coordinate
        if (
            coordinate.scope != ObservationScope(LanguageObservationScope(scope_key=self.site.scope_key))
            or coordinate.path != self.site.path
            or coordinate.owners != self.site.owners
        ):
            return self.empty(self.digest(reference.model_dump_json()), context)
        return super().plan_type(reference, requirement, context, resolver)
