from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.assertions import ArchitectureAssertionKind, ArchitectureAssertionReference
from .....shared.contracts.comparison import (
    ArchitectureFindingDocument,
    AssertionReceipt,
    AssertionStatus,
    StructuralEvaluation,
)
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import ProjectionResult
from .....shared.contracts.manifest import ArchitectureContractManifestUnit
from ..bindings.model import ArchitectureBindingResolution
from .requirements import AssertionRequirements
from .types import ArchitectureTypeComparator


@injectable
@dataclass(frozen=True)
class ArchitectureSignatureComparator:
    types: ArchitectureTypeComparator
    requirements: AssertionRequirements

    def compare(
        self,
        unit: ArchitectureContractManifestUnit,
        bindings: ArchitectureBindingResolution,
        projection: ProjectionResult,
    ) -> StructuralEvaluation:
        owners = {binding.assertion_reference for binding in bindings.classes}
        receipts: list[AssertionReceipt] = []
        findings: list[ArchitectureFindingDocument] = []
        for document in unit.assertions:
            assertion = document.root
            if assertion.kind not in (ArchitectureAssertionKind.PROPERTY, ArchitectureAssertionKind.METHOD):
                continue
            requirements = self.requirements.member(unit, assertion)
            bound = ArchitectureAssertionReference(assertion.owner) in owners
            for position, (location, expected) in enumerate(requirements):
                if bound:
                    evaluation = self.types.fact(assertion.reference(), location, expected, projection)
                else:
                    evaluation = self.types.unknown(
                        assertion.reference(),
                        location,
                        projection.provenance((), ()),
                        UnverifiedReason.PARENT_NOT_BOUND,
                        "The owning declaration or member has no unambiguous source binding.",
                    )
                if position == 0:
                    bound = bound and evaluation.receipts[0].status == AssertionStatus.VERIFIED
                receipts.extend(evaluation.receipts)
                findings.extend(evaluation.findings)
        return StructuralEvaluation(receipts=tuple(receipts), findings=tuple(findings))
