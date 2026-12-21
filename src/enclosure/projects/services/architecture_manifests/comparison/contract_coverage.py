from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureContractCoverage, ArchitectureInventory
from .....shared.contracts.assertions import ArchitectureAssertionReference
from .....shared.contracts.comparison import (
    ArchitectureFindingDocument,
    ArchitectureFindingKind,
    ArchitectureInventoryCounts,
    ArchitectureUnexpectedFinding,
    ArchitectureUnverifiedFinding,
    AssertionReceipt,
    AssertionStatus,
    StructuralEvaluation,
)
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import (
    CorrespondenceProvenance,
    EvidenceContext,
    EvidenceReference,
    FactFacet,
    FilesystemObservation,
    FilesystemScope,
    InventoryCompleteness,
    InventoryEvidence,
    ObservationIdentity,
    SourceEvidence,
    StructuralCoordinate,
)
from .....shared.contracts.manifest import ArchitectureContractManifest
from .....shared.contracts.path import RelativeSourcePath
from .inventory import ArchitectureInventoryResolver
from .model import (
    ArchitectureCoverageEvaluation,
    ArchitectureInventoryIndex,
    ArchitectureUnitEvaluation,
    CoverageDeclarationIdentity,
)


@injectable
@dataclass(frozen=True)
class ArchitectureContractCoverageEvaluator:
    resolver: ArchitectureInventoryResolver

    def compare(
        self,
        manifest: ArchitectureContractManifest,
        evidence: SourceEvidence,
        evaluations: tuple[ArchitectureUnitEvaluation, ...],
    ) -> ArchitectureCoverageEvaluation:
        index = self.resolver.resolve(manifest, evidence, evaluations)
        inventory = manifest.inventory
        observed = index.observed_files
        counts = ArchitectureInventoryCounts(
            observed_files=len(observed),
            declared_files=len(index.declared_files),
            observed_declarations=len(index.observed_declarations),
            bound_declarations=len(index.bound_declarations),
            file_only_files=len(inventory.asset_paths & observed),
            excluded_files=sum(len(filesystem.entries) for filesystem in evidence.filesystems) - len(observed),
        )
        receipts: list[AssertionReceipt] = []
        findings: list[ArchitectureFindingDocument] = []
        if inventory.coverage == ArchitectureContractCoverage.CLOSED:
            declarations: dict[RelativeSourcePath, list[CoverageDeclarationIdentity]] = {
                root.source_root: [] for root in inventory.roots
            }
            files = {
                filesystem.revision.scope.root: [entry.path for entry in filesystem.entries if entry.path in observed]
                for filesystem in evidence.filesystems
            }
            for path in sorted(index.inventories_by_file.keys() - observed, key=lambda path: path.root):
                files[inventory.root_for(path).source_root].append(path)
            for identity in index.observed_declarations:
                declarations[inventory.root_for(identity.path).source_root].append(identity)
            for assertion in manifest.coverage_assertions:
                root = assertion.root.source_root
                filesystem = evidence.filesystems_by_scope[
                    FilesystemScope(root=root, scan_policy=inventory.file_scan_policy)
                ]
                result = self.evaluate_root(
                    assertion.reference(),
                    inventory,
                    filesystem,
                    index,
                    evidence,
                    tuple(files[root]),
                    tuple(declarations[root]),
                )
                receipts.extend(result.receipts)
                findings.extend(result.findings)
        return ArchitectureCoverageEvaluation(
            counts=counts, result=StructuralEvaluation(receipts=tuple(receipts), findings=tuple(findings))
        )

    def evaluate_root(
        self,
        reference: ArchitectureAssertionReference,
        inventory: ArchitectureInventory,
        filesystem: FilesystemObservation,
        index: ArchitectureInventoryIndex,
        evidence: SourceEvidence,
        files: tuple[RelativeSourcePath, ...],
        declarations: tuple[CoverageDeclarationIdentity, ...],
    ) -> StructuralEvaluation:
        proof = filesystem.inventory
        coordinate = proof.coordinate
        findings: list[ArchitectureFindingDocument] = []
        context = EvidenceContext(evidence.inputs)
        file_provenance = context.provenance((), ())
        if proof.completeness != InventoryCompleteness.COMPLETE:
            findings.append(
                self.incomplete(reference, coordinate, file_provenance, (), "The covered file inventory is incomplete.")
            )
        for path in files:
            local = index.inventories_by_file[path]
            unresolved = index.unresolved_by_file[path]
            missing_evidence = not local and not inventory.is_file_only(path)
            incomplete = (
                missing_evidence
                or bool(unresolved)
                or any(item.completeness != InventoryCompleteness.COMPLETE for item in local)
            )
            unexpected = path in index.observed_files and path not in index.declared_files
            if not unexpected and not incomplete:
                continue
            location = StructuralCoordinate(
                scope=coordinate.scope, path=path, owners=(), member=coordinate.member, facet=FactFacet.FILE
            )
            observations: tuple[EvidenceReference, ...] = ()
            if path in index.observed_files:
                observed = EvidenceReference(
                    capture_digest=evidence.inputs.filesystem_digest,
                    coordinate=location,
                    observation=ObservationIdentity(path),
                )
                observations = (observed,)
                if unexpected:
                    findings.append(self.unexpected(reference, observed, proof, file_provenance))
            if incomplete:
                provenance = context.provenance((), unresolved)
                findings.append(
                    self.incomplete(
                        reference,
                        location.at(FactFacet.DECLARATION_NAME, coordinate.member),
                        provenance,
                        (*provenance.source_evidence, *observations),
                        "No complete declaration inventory establishes closed coverage for this file.",
                    )
                )
        for identity in declarations:
            if identity in index.bound_declarations or identity in index.uncertain_declarations:
                continue
            provenance = context.provenance(index.observed_declarations[identity], ())
            findings.append(self.unexpected(reference, provenance.source_evidence[0], proof, provenance))
        status = (
            AssertionStatus.MISMATCHED
            if any(item.root.kind == ArchitectureFindingKind.UNEXPECTED for item in findings)
            else AssertionStatus.UNVERIFIED
            if findings or not index.uncertain_declarations.isdisjoint(declarations)
            else AssertionStatus.VERIFIED
        )
        provenance = context.provenance(
            tuple(fact for identity in declarations for fact in index.observed_declarations[identity]),
            tuple(item for path in files for item in index.unresolved_by_file[path]),
        )
        receipt = AssertionReceipt(
            assertion_reference=reference, coordinate=coordinate, status=status, provenance=provenance
        )
        return StructuralEvaluation(receipts=(receipt,), findings=tuple(findings))

    def unexpected(
        self,
        reference: ArchitectureAssertionReference,
        observed: EvidenceReference,
        inventory: InventoryEvidence,
        provenance: CorrespondenceProvenance,
    ) -> ArchitectureFindingDocument:
        return ArchitectureFindingDocument(
            ArchitectureUnexpectedFinding(
                assertion_reference=reference,
                coordinate=observed.coordinate,
                provenance=provenance,
                observed=observed,
                inventory=inventory,
            )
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
