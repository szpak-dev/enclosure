from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.assertions import ArchitectureAssertionKind
from .....shared.contracts.comparison import (
    ArchitectureFindingKind,
    AssertionReceipt,
    AssertionStatus,
    StructuralEvaluation,
)
from .....shared.contracts.evidence import (
    CorrespondenceProvenance,
    EvidenceReference,
    ObservationIdentity,
    ProjectionResult,
)
from .....shared.contracts.manifest import ArchitectureContractManifestUnit
from ..bindings.model import ArchitectureBindingResolution


@injectable
@dataclass(frozen=True)
class ArchitectureObservationCoverageEvaluator:
    def evaluate(
        self,
        unit: ArchitectureContractManifestUnit,
        bindings: ArchitectureBindingResolution,
        projection: ProjectionResult,
    ) -> StructuralEvaluation:
        files = {binding.assertion_reference: binding for binding in bindings.files}
        classes = {binding.assertion_reference: binding for binding in bindings.classes}
        failures = {finding.root.assertion_reference: finding.root for finding in bindings.findings}
        receipts: list[AssertionReceipt] = []
        for document in unit.assertions:
            assertion = document.root
            if assertion.kind not in (ArchitectureAssertionKind.FILE, ArchitectureAssertionKind.CLASS):
                continue
            reference = assertion.reference()
            if reference in failures:
                finding = failures[reference]
                coordinate = finding.coordinate
                status = (
                    AssertionStatus.UNVERIFIED
                    if finding.kind == ArchitectureFindingKind.UNVERIFIED
                    else AssertionStatus.MISMATCHED
                )
                provenance = finding.provenance
            elif assertion.kind == ArchitectureAssertionKind.FILE:
                coordinate = files[reference].coordinate
                entry = files[reference].observed_file
                status = AssertionStatus.VERIFIED
                provenance = CorrespondenceProvenance(
                    inputs=projection.inputs,
                    profiles=(),
                    rules=(),
                    nominal_binding_ids=(),
                    source_evidence=(
                        EvidenceReference(
                            capture_digest=projection.inputs.filesystem_digest,
                            coordinate=coordinate,
                            observation=ObservationIdentity(entry.path),
                        ),
                    ),
                )
            else:
                binding = classes[reference]
                coordinate = binding.coordinate
                status = AssertionStatus.VERIFIED
                provenance = projection.provenance(binding.facts, ())
            receipts.append(
                AssertionReceipt(
                    assertion_reference=reference,
                    coordinate=coordinate,
                    status=status,
                    provenance=provenance,
                )
            )
        return StructuralEvaluation(receipts=tuple(receipts), findings=())
