from dataclasses import dataclass

from modwire.application import SourceTypeNode

from .......shared.contracts.correspondence import CorrespondenceContext
from .......shared.contracts.evidence import (
    DeclarationCoordinate,
    EstablishedFact,
    EvidenceReference,
    FactFacet,
    FactValue,
    LanguageObservationScope,
    MemberCoordinate,
    NameFact,
    ObservationIdentity,
    ObservationScope,
    SourceEvidence,
    StructuralCoordinate,
    UniversalFact,
)
from .......shared.contracts.path import RelativeSourcePath
from .model import RuleNotApplicable, RuleProjected, RuleProjectionResult
from .resolver import TypeProjectionResolver
from .rule import ProjectionRule


@dataclass(frozen=True)
class DeclarationProjectionRule(ProjectionRule):
    def project(
        self, evidence: SourceEvidence, context: CorrespondenceContext, resolver: TypeProjectionResolver
    ) -> RuleProjectionResult:
        established: list[EstablishedFact] = []
        for capture in evidence.captures:
            if capture.scope.key != context.scope.key:
                continue
            for file in capture.code_map.code_map.extraction.files.values():
                path = capture.scope.root.join(RelativeSourcePath(file.file_id))
                for declaration in file.declarations:
                    coordinate = StructuralCoordinate(
                        scope=ObservationScope(LanguageObservationScope(scope_key=context.scope.key)),
                        path=path,
                        owners=capture.declaration_owners[declaration.declaration_id],
                        member=MemberCoordinate(DeclarationCoordinate()),
                        facet=FactFacet.DECLARATION_NAME,
                    )
                    reference = EvidenceReference(
                        capture_digest=capture.revision.digest,
                        coordinate=coordinate,
                        observation=ObservationIdentity(declaration.declaration_id),
                    )
                    established.append(
                        EstablishedFact(
                            fact=UniversalFact(coordinate=coordinate, value=FactValue(NameFact(name=declaration.name))),
                            provenance=self.provenance(reference, evidence, context),
                        )
                    )
        return RuleProjectionResult(RuleProjected(established=tuple(established), unresolved=()))

    def project_type(
        self,
        node: SourceTypeNode,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
        resolver: TypeProjectionResolver,
    ) -> RuleProjectionResult:
        return RuleProjectionResult(RuleNotApplicable())
