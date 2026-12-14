from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureContractCoverage
from .....shared.contracts.assertions import ArchitectureAssertionKind, ArchitectureAssertionReference
from .....shared.contracts.comparison import (
    ArchitectureFindingDocument,
    ArchitectureFindingKind,
    ArchitectureUnexpectedFinding,
    ArchitectureUnverifiedFinding,
    AssertionReceipt,
    AssertionStatus,
    StructuralEvaluation,
)
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import (
    CorrespondenceProvenance,
    EstablishedFact,
    EvidenceReference,
    FactFacet,
    FilesystemEntry,
    FilesystemObservation,
    InventoryCompleteness,
    InventoryEvidence,
    ObservationIdentity,
    ProjectionResult,
    SourceEvidence,
    StructuralCoordinate,
    UnresolvedFact,
)
from .....shared.contracts.manifest import ArchitectureContractManifestUnit
from .....shared.contracts.path import RelativeSourcePath
from ..bindings.model import ArchitectureBindingResolution
from .model import CoverageDeclarationIdentity


@injectable
@dataclass(frozen=True)
class ArchitectureContractCoverageEvaluator:
    def compare(
        self,
        unit: ArchitectureContractManifestUnit,
        filesystem: FilesystemObservation,
        projection: ProjectionResult,
        bindings: ArchitectureBindingResolution,
        evidence: SourceEvidence,
    ) -> StructuralEvaluation:
        if unit.coverage != ArchitectureContractCoverage.CLOSED:
            return StructuralEvaluation(receipts=(), findings=())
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
        files = {
            entry.path: entry
            for entry in filesystem.entries
            if entry.path.is_within(unit.source_root) and not any(entry.path.is_within(path) for path in excluded)
        }
        facts: dict[RelativeSourcePath, list[EstablishedFact]] = {path: [] for path in files}
        unresolved: dict[RelativeSourcePath, list[UnresolvedFact]] = {path: [] for path in files}
        inventories: dict[RelativeSourcePath, list[InventoryEvidence]] = {path: [] for path in files}
        declarations: list[EstablishedFact] = []
        for fact in projection.established:
            location = fact.fact.coordinate
            if (
                location.facet == FactFacet.DECLARATION_NAME
                and location.path.is_within(unit.source_root)
                and not any(location.path.is_within(path) for path in excluded)
            ):
                declarations.append(fact)
                if location.path in files:
                    facts[location.path].append(fact)
        for unknown in projection.unresolved:
            location = unknown.coordinate
            if location.facet == FactFacet.DECLARATION_NAME and location.path in files:
                unresolved[location.path].append(unknown)
        for item in projection.inventories:
            location = item.coordinate
            if location.facet == FactFacet.DECLARATION_NAME and location.path in files:
                inventories[location.path].append(item)
        pending = tuple(
            document.root
            for document in bindings.findings
            if document.root.kind == ArchitectureFindingKind.UNVERIFIED
            and document.root.coordinate.facet == FactFacet.DECLARATION_NAME
        )
        provenance = projection.provenance(
            tuple(declarations), tuple(item for group in unresolved.values() for item in group)
        )
        unexpected = (
            *self.unexpected_files(unit, tuple(files.values()), reference, coordinate, inventory, provenance),
            *self.unexpected_classes(
                tuple(declarations), bindings, pending, reference, inventory, projection, evidence
            ),
        )
        findings = list(unexpected)
        findings.extend(
            ArchitectureFindingDocument(
                ArchitectureUnverifiedFinding(
                    assertion_reference=reference,
                    coordinate=item.coordinate,
                    provenance=item.provenance,
                    reason=item.reason,
                    detail=item.detail,
                    observations=item.observations,
                )
            )
            for item in pending
        )
        if inventory.completeness != InventoryCompleteness.COMPLETE:
            findings.append(
                self.incomplete(reference, coordinate, provenance, (), "The covered file inventory is incomplete.")
            )
        for path in files:
            local = inventories[path]
            if (
                not local
                or unresolved[path]
                or any(item.completeness != InventoryCompleteness.COMPLETE for item in local)
            ):
                location = StructuralCoordinate(
                    scope=coordinate.scope,
                    path=path,
                    owners=coordinate.owners,
                    member=coordinate.member,
                    facet=FactFacet.DECLARATION_NAME,
                )
                file_reference = EvidenceReference(
                    capture_digest=provenance.inputs.filesystem_digest,
                    coordinate=StructuralCoordinate(
                        scope=coordinate.scope,
                        path=path,
                        owners=coordinate.owners,
                        member=coordinate.member,
                        facet=FactFacet.FILE,
                    ),
                    observation=ObservationIdentity(path),
                )
                local_provenance = projection.provenance(tuple(facts[path]), tuple(unresolved[path]))
                findings.append(
                    self.incomplete(
                        reference,
                        location,
                        local_provenance,
                        (*local_provenance.source_evidence, file_reference),
                        "No complete declaration inventory establishes closed coverage for this file.",
                    )
                )
        status = (
            AssertionStatus.MISMATCHED
            if unexpected
            else AssertionStatus.UNVERIFIED
            if findings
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

    def incomplete(
        self,
        reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        provenance: CorrespondenceProvenance,
        observations: tuple[EvidenceReference, ...],
        detail: str,
    ) -> ArchitectureFindingDocument:
        return ArchitectureFindingDocument(
            ArchitectureUnverifiedFinding(
                assertion_reference=reference,
                coordinate=coordinate,
                provenance=provenance,
                reason=UnverifiedReason.INCOMPLETE_INVENTORY,
                detail=detail,
                observations=observations,
            )
        )

    def unexpected_files(
        self,
        unit: ArchitectureContractManifestUnit,
        entries: tuple[FilesystemEntry, ...],
        assertion_reference: ArchitectureAssertionReference,
        coordinate: StructuralCoordinate,
        inventory: InventoryEvidence,
        provenance: CorrespondenceProvenance,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        declared = {
            item.path for document in unit.assertions if (item := document.root).kind == ArchitectureAssertionKind.FILE
        }
        findings: list[ArchitectureFindingDocument] = []
        for entry in entries:
            if entry.path in declared:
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
                            capture_digest=provenance.inputs.filesystem_digest,
                            coordinate=location,
                            observation=ObservationIdentity(entry.path),
                        ),
                        inventory=inventory,
                    )
                )
            )
        return tuple(findings)

    def declaration_identity(
        self, reference: EvidenceReference, evidence: SourceEvidence
    ) -> CoverageDeclarationIdentity:
        language, declaration = evidence.declarations_by_observation[(reference.capture_digest, reference.observation)]
        return CoverageDeclarationIdentity(
            language=language,
            path=reference.coordinate.path,
            family=declaration.family,
            qualified_name=declaration.qualified_name,
            ordinal=declaration.ordinal,
            content_digest=declaration.content_digest,
        )

    def unexpected_classes(
        self,
        facts: tuple[EstablishedFact, ...],
        bindings: ArchitectureBindingResolution,
        pending: tuple[ArchitectureUnverifiedFinding, ...],
        assertion_reference: ArchitectureAssertionReference,
        inventory: InventoryEvidence,
        projection: ProjectionResult,
        evidence: SourceEvidence,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        identities = {
            reference: self.declaration_identity(reference, evidence)
            for reference in {reference for fact in facts for reference in fact.provenance.source_evidence}
        }
        declared = {
            identities[reference]
            for binding in bindings.classes
            for fact in binding.facts
            for reference in fact.provenance.source_evidence
        }
        candidates = {
            reference
            for finding in pending
            for fact in projection.facts_at(finding.coordinate)
            for reference in fact.provenance.source_evidence
        }
        uncertain = {identities[reference] for reference in candidates & identities.keys()}
        observed: dict[CoverageDeclarationIdentity, list[EstablishedFact]] = {}
        for fact in facts:
            for reference in fact.provenance.source_evidence:
                identity = identities[reference]
                if identity not in observed:
                    observed[identity] = []
                observed[identity].append(fact)
        findings: list[ArchitectureFindingDocument] = []
        for identity, group in observed.items():
            if identity in declared or identity in uncertain:
                continue
            provenance = projection.provenance(tuple(group), ())
            reference = provenance.source_evidence[0]
            findings.append(
                ArchitectureFindingDocument(
                    ArchitectureUnexpectedFinding(
                        assertion_reference=assertion_reference,
                        coordinate=reference.coordinate,
                        provenance=provenance,
                        observed=reference,
                        inventory=inventory,
                    )
                )
            )
        return tuple(findings)
