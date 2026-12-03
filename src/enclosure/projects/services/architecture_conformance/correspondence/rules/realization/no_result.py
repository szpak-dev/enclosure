from dataclasses import dataclass

from .......diagrams.contracts.structure.model import TypeReference
from .......diagrams.contracts.structure.requirements import ResultRequirementKind
from .....architecture_manifests.assertions.model import ArchitectureAssertionKind
from ....evidence.model import DeclarationCoordinate, FactFacet, MemberCoordinate
from ...model import CorrespondenceContext, NoResultSourceRepresentation, RuleRevision, SourceRepresentation
from ...requirements.model import (
    AdmissibleRealizations,
    RealizationRequirementReference,
    RealizationResult,
    UniversalRequirements,
)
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
