from dataclasses import dataclass

from .......shared.contracts.correspondence import (
    CorrespondenceContext,
    NoResultSourceRepresentation,
    RuleRevision,
    SourceRepresentation,
)
from .......shared.contracts.realization import (
    AdmissibleRealizations,
    RealizationRequirementReference,
    RealizationResult,
    UniversalRequirements,
)
from .......shared.contracts.universal import TypeReference
from .resolver import TypeRealizationResolver
from .rule import RealizationRule


@dataclass(frozen=True)
class NoResultRealizationRule(RealizationRule):
    source: NoResultSourceRepresentation
    revision: RuleRevision

    def plan(
        self,
        requirements: UniversalRequirements,
        context: CorrespondenceContext,
        resolver: TypeRealizationResolver,
    ) -> RealizationResult:
        candidates = tuple(
            self.candidate(
                requirement,
                SourceRepresentation(self.source),
            )
            for requirement in requirements.no_result_requests
            if requirement.in_scope(context.scope)
        )
        return RealizationResult(
            AdmissibleRealizations(
                requirements_digest=requirements.digest,
                provenance=self.provenance(context),
                candidates=candidates,
            )
        )

    def plan_type(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
        resolver: TypeRealizationResolver,
    ) -> RealizationResult:
        return self.empty(self.digest(reference.model_dump_json()), context)
