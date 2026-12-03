from dataclasses import dataclass

from wireup import injectable

from .....diagrams.contracts.structure.requirements import TypeRequirement, TypeRequirementKind
from ...architecture_conformance.correspondence.model import UnverifiedReason
from ...architecture_conformance.evidence.model import (
    CorrespondenceProvenance,
    EvidenceReference,
    FactFacet,
    FactValue,
    InventoryCompleteness,
    ProjectionResult,
    StructuralCoordinate,
    TypeFact,
)
from ..assertions.model import ArchitectureAssertionReference
from .model import (
    ArchitectureDifferenceDocument,
    ArchitectureFindingDocument,
    ArchitectureMismatchFinding,
    ArchitectureMissingFinding,
    ArchitectureStructuralDifference,
    ArchitectureUnverifiedFinding,
    AssertionReceipt,
    AssertionStatus,
    StructuralEvaluation,
)


@injectable
@dataclass(frozen=True)
class ArchitectureTypeComparator:
    def compare(
        self,
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        expected: TypeRequirement,
        observed: ProjectionResult,
    ) -> StructuralEvaluation:
        if expected.root.kind == TypeRequirementKind.NOT_ASSERTED:
            return StructuralEvaluation(receipts=(), findings=())
        return self.fact(
            assertion_reference,
            coordinate,
            FactValue(TypeFact(reference=expected.root.reference)),
            observed,
        )

    def evaluation(
        self,
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        provenance: CorrespondenceProvenance,
        status: AssertionStatus,
        findings: tuple[ArchitectureFindingDocument, ...],
    ) -> StructuralEvaluation:
        return StructuralEvaluation(
            receipts=(
                AssertionReceipt(
                    assertion_reference=assertion_reference,
                    coordinate=coordinate,
                    status=status,
                    provenance=provenance,
                ),
            ),
            findings=findings,
        )

    def unknown(
        self,
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        provenance: CorrespondenceProvenance,
        reason: UnverifiedReason,
        detail: str,
        observations: tuple[EvidenceReference, ...] = (),
    ) -> StructuralEvaluation:
        finding = ArchitectureUnverifiedFinding(
            assertion_reference=assertion_reference,
            coordinate=coordinate,
            provenance=provenance,
            reason=reason,
            detail=detail,
            observations=observations,
        )
        return self.evaluation(
            assertion_reference,
            coordinate,
            provenance,
            AssertionStatus.UNVERIFIED,
            (ArchitectureFindingDocument(finding),),
        )

    def fact(
        self,
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        expected: FactValue,
        observed: ProjectionResult,
    ) -> StructuralEvaluation:
        facts = tuple(item for item in observed.established if item.fact.coordinate == coordinate)
        unresolved = tuple(item for item in observed.unresolved if item.coordinate == coordinate)
        provenance = observed.provenance(facts, unresolved)
        observations = provenance.source_evidence
        if unresolved:
            findings = tuple(
                ArchitectureFindingDocument(
                    ArchitectureUnverifiedFinding(
                        assertion_reference=assertion_reference,
                        coordinate=coordinate,
                        provenance=item.provenance,
                        reason=item.reason,
                        detail=item.detail,
                        observations=item.provenance.source_evidence,
                    )
                )
                for item in unresolved
            )
            return self.evaluation(
                assertion_reference,
                coordinate,
                provenance,
                AssertionStatus.UNVERIFIED,
                findings,
            )
        if coordinate.facet in (FactFacet.DECLARATION_NAME, FactFacet.PROPERTY_NAME, FactFacet.OPERATION_NAME):
            occurrences = {(reference.capture_digest, reference.observation) for reference in observations}
            if len(occurrences) > 1:
                reason = (
                    UnverifiedReason.AMBIGUOUS_OPERATION
                    if coordinate.facet == FactFacet.OPERATION_NAME
                    else UnverifiedReason.AMBIGUOUS_DECLARATION
                )
                return self.unknown(
                    assertion_reference,
                    coordinate,
                    provenance,
                    reason,
                    "Multiple source occurrences match this coordinate.",
                    observations,
                )
        if not facts:
            return self.absence(assertion_reference, coordinate, observed, provenance)
        values = {item.fact.value for item in facts}
        if len(values) > 1:
            return self.unknown(
                assertion_reference,
                coordinate,
                provenance,
                UnverifiedReason.AMBIGUOUS_RULES,
                "Source evidence establishes competing values for this facet.",
                observations,
            )
        value = facts[0].fact.value
        if value == expected:
            return self.evaluation(
                assertion_reference,
                coordinate,
                provenance,
                AssertionStatus.VERIFIED,
                (),
            )
        difference = ArchitectureStructuralDifference(
            coordinate=coordinate,
            expected=expected,
            observed=value,
        )
        finding = ArchitectureMismatchFinding(
            assertion_reference=assertion_reference,
            coordinate=coordinate,
            provenance=provenance,
            differences=(ArchitectureDifferenceDocument(difference),),
        )
        return self.evaluation(
            assertion_reference,
            coordinate,
            provenance,
            AssertionStatus.MISMATCHED,
            (ArchitectureFindingDocument(finding),),
        )

    def absence(
        self,
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        observed: ProjectionResult,
        provenance: CorrespondenceProvenance,
    ) -> StructuralEvaluation:
        inventories = tuple(
            item
            for item in observed.inventories
            if item.coordinate.scope == coordinate.scope
            and item.coordinate.path == coordinate.path
            and item.coordinate.facet == coordinate.facet
            and (coordinate.facet == FactFacet.DECLARATION_NAME or item.coordinate.owners == coordinate.owners)
        )
        if not inventories or any(item.completeness != InventoryCompleteness.COMPLETE for item in inventories):
            return self.unknown(
                assertion_reference,
                coordinate,
                provenance,
                UnverifiedReason.TYPE_NOT_OBSERVED,
                "No complete positive evidence establishes this asserted facet.",
            )
        finding = ArchitectureMissingFinding(
            assertion_reference=assertion_reference,
            coordinate=coordinate,
            provenance=provenance,
            inventory=inventories[0],
        )
        return self.evaluation(
            assertion_reference,
            coordinate,
            provenance,
            AssertionStatus.MISMATCHED,
            (ArchitectureFindingDocument(finding),),
        )
