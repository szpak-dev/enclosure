from dataclasses import dataclass

from wireup import injectable

from ...architecture_conformance.evidence.model import (
    CorrespondenceProvenance,
    EvidenceReference,
    ObservationIdentity,
    ProjectionResult,
)
from ..assertions.model import ArchitectureAssertionKind
from ..bindings.model import ArchitectureBindingResolution
from ..model import ArchitectureContractManifest
from .model import ArchitectureFindingKind, AssertionReceipt, AssertionStatus, StructuralEvaluation


@injectable
@dataclass(frozen=True)
class ArchitectureObservationCoverageEvaluator:
    def evaluate(
        self,
        manifest: ArchitectureContractManifest,
        bindings: ArchitectureBindingResolution,
        projection: ProjectionResult,
    ) -> StructuralEvaluation:
        files = {binding.assertion_reference: binding for binding in bindings.files}
        classes = {binding.assertion_reference: binding for binding in bindings.classes}
        failures = {finding.root.assertion_reference: finding.root for finding in bindings.findings}
        receipts: list[AssertionReceipt] = []
        for unit in manifest.units:
            coordinates = unit.coordinates()
            for document in unit.assertions:
                assertion = document.root
                if assertion.kind not in (ArchitectureAssertionKind.FILE, ArchitectureAssertionKind.CLASS):
                    continue
                reference = assertion.reference()
                coordinate = coordinates[reference]
                if reference in failures:
                    finding = failures[reference]
                    status = (
                        AssertionStatus.UNVERIFIED
                        if finding.kind == ArchitectureFindingKind.UNVERIFIED
                        else AssertionStatus.MISMATCHED
                    )
                    provenance = finding.provenance
                elif assertion.kind == ArchitectureAssertionKind.FILE:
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
                    status = AssertionStatus.VERIFIED
                    provenance = projection.provenance(
                        tuple(item for item in binding.facts if item.fact.coordinate == coordinate),
                        (),
                    )
                receipts.append(
                    AssertionReceipt(
                        assertion_reference=reference,
                        coordinate=coordinate,
                        status=status,
                        provenance=provenance,
                    )
                )
        return StructuralEvaluation(receipts=tuple(receipts), findings=())
