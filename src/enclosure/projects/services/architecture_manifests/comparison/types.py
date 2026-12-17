from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.assertions import ArchitectureAssertionReference
from .....shared.contracts.comparison import (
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
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import (
    CorrespondenceProvenance,
    DeclarationCoordinate,
    EvidenceReference,
    FactFacet,
    FactValue,
    InventoryCompleteness,
    MemberCoordinate,
    ProjectionResult,
    StructuralCoordinate,
    TypeFact,
)
from .....shared.contracts.structure import TypeRequirement, TypeRequirementKind
from .....shared.contracts.universal import TypeReference, UniversalContractModel
from .....shared.contracts.vocabulary import ConstructorKind


@injectable
@dataclass(frozen=True)
class ArchitectureTypeComparator:
    def expected_type(self, reference: TypeReference, model: UniversalContractModel) -> TypeReference:
        declaration = model.resolve(reference.declaration)
        if declaration.alternatives:
            return ConstructorKind.CHOICE.reference(
                tuple(TypeReference(declaration=item, arguments=()) for item in declaration.alternatives)
            )
        if not reference.arguments:
            return reference
        arguments = tuple(self.expected_type(argument, model) for argument in reference.arguments)
        if reference.declaration == ConstructorKind.CHOICE.identity:
            return ConstructorKind.CHOICE.reference(arguments)
        return TypeReference(declaration=reference.declaration, arguments=arguments)

    def expected_fact(self, reference: TypeReference, model: UniversalContractModel) -> FactValue:
        return FactValue(TypeFact(reference=self.expected_type(reference, model)))

    def compare(
        self,
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        expected: TypeRequirement,
        observed: ProjectionResult,
        model: UniversalContractModel,
    ) -> StructuralEvaluation:
        if expected.root.kind == TypeRequirementKind.NOT_ASSERTED:
            return StructuralEvaluation(receipts=(), findings=())
        return self.fact(
            assertion_reference,
            coordinate,
            self.expected_fact(expected.root.reference, model),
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
        facts = observed.facts_at(coordinate)
        unresolved = observed.unresolved_at(coordinate)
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
        inventories = observed.inventories_at(
            StructuralCoordinate(
                scope=coordinate.scope,
                path=coordinate.path,
                owners=() if coordinate.facet == FactFacet.DECLARATION_NAME else coordinate.owners,
                member=MemberCoordinate(DeclarationCoordinate()),
                facet=coordinate.facet,
            )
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
