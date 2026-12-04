from dataclasses import dataclass

from .......shared.contracts.assertions import ArchitectureAssertionKind
from .......shared.contracts.correspondence import (
    CorrespondenceContext,
    NoResultSourceRepresentation,
    RuleRevision,
    SourceRepresentation,
)
from .......shared.contracts.evidence import DeclarationCoordinate, FactFacet, MemberCoordinate
from .......shared.contracts.realization import (
    AdmissibleRealizations,
    RealizationRequirementReference,
    RealizationResult,
    UniversalRequirements,
)
from .......shared.contracts.structure import ResultRequirementKind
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
                RealizationRequirementReference(
                    assertion=assertion.reference(),
                    facet=FactFacet.RESULT,
                    member=MemberCoordinate(DeclarationCoordinate()),
                ),
                SourceRepresentation(self.source),
            )
            for document in requirements.assertions
            if (assertion := document.root).kind == ArchitectureAssertionKind.METHOD
            and assertion.operation.result.root.kind == ResultRequirementKind.NO_VALUE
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
