from dataclasses import dataclass

from wireup import injectable

from ...architecture_conformance.correspondence.model import UnverifiedReason
from ...architecture_conformance.evidence.model import (
    CorrespondenceProvenance,
    EstablishedFact,
    EvidenceReference,
    FactFacet,
    FilesystemObservation,
    InventoryCompleteness,
    InventoryEvidence,
    ObservationIdentity,
    ProjectionResult,
    StructuralCoordinate,
)
from ...architecture_contracts.model import ArchitectureContractCoverage
from ..assertions.model import ArchitectureAssertionKind, ArchitectureAssertionReference
from ..model import ArchitectureContractManifest, ArchitectureContractManifestUnit
from .model import (
    ArchitectureFindingDocument,
    ArchitectureUnexpectedFinding,
    ArchitectureUnverifiedFinding,
    AssertionReceipt,
    AssertionStatus,
    StructuralEvaluation,
)


@injectable
@dataclass(frozen=True)
class ArchitectureContractCoverageEvaluator:
    def compare(
        self,
        manifest: ArchitectureContractManifest,
        filesystem: FilesystemObservation,
        projection: ProjectionResult,
    ) -> StructuralEvaluation:
        evaluations = tuple(
            self.unit(unit, filesystem, projection)
            for unit in manifest.units
            if unit.coverage == ArchitectureContractCoverage.CLOSED
        )
        return StructuralEvaluation(
            receipts=tuple(receipt for evaluation in evaluations for receipt in evaluation.receipts),
            findings=tuple(finding for evaluation in evaluations for finding in evaluation.findings),
        )

    def unit(
        self,
        unit: ArchitectureContractManifestUnit,
        filesystem: FilesystemObservation,
        projection: ProjectionResult,
    ) -> StructuralEvaluation:
        coordinates = unit.coordinates()
        assertion = next(
            document.root for document in unit.assertions if document.root.kind == ArchitectureAssertionKind.COVERAGE
        )
        reference = assertion.reference()
        coordinate = coordinates[reference]
        inventory = next(
            item
            for item in filesystem.inventories
            if item.root == unit.source_root and item.exclusions == unit.exclusions
        )
        excluded = tuple(unit.source_root.join(item.path) for item in unit.exclusions)
        declared_facts = tuple(
            item
            for item in projection.established
            if item.fact.coordinate.facet == FactFacet.DECLARATION_NAME
            and item.fact.coordinate.path.is_within(unit.source_root)
            and not any(item.fact.coordinate.path.is_within(path) for path in excluded)
        )
        provenance = projection.provenance(declared_facts, ())
        unexpected = (
            *self.unexpected_files(unit, filesystem, reference, coordinate, inventory, provenance),
            *self.unexpected_classes(unit, declared_facts, reference, inventory),
        )
        local = tuple(
            item
            for item in projection.inventories
            if item.coordinate.path.is_within(unit.source_root)
            and item.coordinate.facet == FactFacet.DECLARATION_NAME
            and not any(item.coordinate.path.is_within(path) for path in excluded)
        )
        incomplete = inventory.completeness != InventoryCompleteness.COMPLETE or any(
            item.completeness != InventoryCompleteness.COMPLETE for item in local
        )
        findings = list(unexpected)
        if incomplete:
            findings.append(
                ArchitectureFindingDocument(
                    ArchitectureUnverifiedFinding(
                        assertion_reference=reference,
                        coordinate=coordinate,
                        provenance=provenance,
                        reason=UnverifiedReason.INCOMPLETE_INVENTORY,
                        detail="Modwire evidence does not establish complete inventory for this closed scope.",
                        observations=(),
                    )
                )
            )
        status = (
            AssertionStatus.MISMATCHED
            if unexpected
            else AssertionStatus.UNVERIFIED
            if incomplete
            else AssertionStatus.VERIFIED
        )
        return StructuralEvaluation(
            receipts=(
                AssertionReceipt(
                    assertion_reference=reference,
                    coordinate=coordinate,
                    status=status,
                    provenance=provenance,
                ),
            ),
            findings=tuple(findings),
        )

    def unexpected_files(
        self,
        unit: ArchitectureContractManifestUnit,
        filesystem: FilesystemObservation,
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        inventory: InventoryEvidence,
        provenance: CorrespondenceProvenance,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        files = {
            item.path for document in unit.assertions if (item := document.root).kind == ArchitectureAssertionKind.FILE
        }
        excluded = tuple(unit.source_root.join(item.path) for item in unit.exclusions)
        findings: list[ArchitectureFindingDocument] = []
        for entry in filesystem.entries:
            if not entry.path.is_within(unit.source_root) or any(entry.path.is_within(path) for path in excluded):
                continue
            if entry.path in files:
                continue
            location = StructuralCoordinate(
                scope=coordinate.scope,
                path=entry.path,
                owners=coordinate.owners,
                member=coordinate.member,
                facet=coordinate.facet,
            )
            findings.append(
                ArchitectureFindingDocument(
                    ArchitectureUnexpectedFinding(
                        assertion_reference=assertion_reference,
                        coordinate=location,
                        provenance=provenance,
                        observed=EvidenceReference(
                            capture_digest=filesystem.digest,
                            coordinate=location,
                            observation=ObservationIdentity(entry.path),
                        ),
                        inventory=inventory,
                    )
                )
            )
        return tuple(findings)

    def unexpected_classes(
        self,
        unit: ArchitectureContractManifestUnit,
        facts: tuple[EstablishedFact, ...],
        assertion_reference: ArchitectureAssertionReference,
        inventory: InventoryEvidence,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        coordinates = unit.coordinates()
        classes = {
            coordinates[item.reference()]
            for document in unit.assertions
            if (item := document.root).kind == ArchitectureAssertionKind.CLASS
        }
        seen: set[EvidenceReference] = set()
        findings: list[ArchitectureFindingDocument] = []
        for fact in facts:
            if fact.fact.coordinate in classes:
                continue
            for reference in fact.provenance.source_evidence:
                if reference in seen:
                    continue
                seen.add(reference)
                findings.append(
                    ArchitectureFindingDocument(
                        ArchitectureUnexpectedFinding(
                            assertion_reference=assertion_reference,
                            coordinate=fact.fact.coordinate,
                            provenance=fact.provenance,
                            observed=reference,
                            inventory=inventory,
                        )
                    )
                )
        return tuple(findings)
