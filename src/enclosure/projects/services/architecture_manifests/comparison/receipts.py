from collections import defaultdict
from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.assertions import ArchitectureAssertionKind
from .....shared.contracts.comparison import (
    ArchitectureFindingDocument,
    ArchitectureFindingKind,
    ArchitectureUnverifiedFinding,
    AssertionReceipt,
    AssertionRequirement,
    AssertionStatus,
    StructuralEvaluation,
)
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import (
    CorrespondenceProvenance,
    EvidenceContext,
    EvidenceReference,
    ObservationScopeKind,
)
from .....shared.contracts.identity import ConformanceInputRevision, SourceCaptureRevision
from .....shared.contracts.manifest import ArchitectureContractManifest
from .requirements import AssertionRequirements


@injectable
@dataclass(frozen=True)
class ReceiptReconciler:
    requirements: AssertionRequirements

    def reconcile(
        self,
        manifest: ArchitectureContractManifest,
        inputs: ConformanceInputRevision,
        evaluation: StructuralEvaluation,
    ) -> StructuralEvaluation:
        required = set(self.requirements.mandatory(manifest))
        received: dict[AssertionRequirement, list[AssertionReceipt]] = defaultdict(list)
        for receipt in evaluation.receipts:
            key = AssertionRequirement(assertion_reference=receipt.assertion_reference, coordinate=receipt.coordinate)
            received[key].append(receipt)
        findings: list[ArchitectureFindingDocument] = []
        receipts: dict[AssertionRequirement, AssertionReceipt] = {}
        gaps: dict[AssertionRequirement, UnverifiedReason] = {}
        captures = {capture.scope_key: capture for capture in inputs.captures}
        for key in required:
            group = received[key]
            if not group:
                gaps[key] = UnverifiedReason.MISSING_RECEIPT
            elif len(group) > 1:
                gaps[key] = (
                    UnverifiedReason.DUPLICATE_RECEIPT
                    if all(item == group[0] for item in group)
                    else UnverifiedReason.CONFLICTING_RECEIPTS
                )
            elif manifest.digest != inputs.manifest_digest or not self.supported(group[0], inputs, captures):
                gaps[key] = UnverifiedReason.STALE_EVIDENCE
            else:
                receipts[key] = group[0]
        for extra in received.keys() - required:
            gaps[extra] = UnverifiedReason.UNEXPECTED_RECEIPT

        coverage = {
            key.assertion_reference: key
            for key in required
            if key.assertion_reference.root.kind == ArchitectureAssertionKind.COVERAGE
        }
        explained: dict[AssertionRequirement, set[AssertionStatus]] = defaultdict(set)
        for document in evaluation.findings:
            finding = document.root
            key = AssertionRequirement(assertion_reference=finding.assertion_reference, coordinate=finding.coordinate)
            if finding.assertion_reference in coverage:
                key = coverage[finding.assertion_reference]
            additional: tuple[EvidenceReference, ...] = ()
            if finding.kind == ArchitectureFindingKind.UNVERIFIED:
                additional = finding.observations
            elif finding.kind == ArchitectureFindingKind.UNEXPECTED:
                additional = (finding.observed,)
            if manifest.digest != inputs.manifest_digest or not self.current(
                finding.provenance, inputs, captures, additional
            ):
                gaps[key] = UnverifiedReason.STALE_EVIDENCE
                continue
            findings.append(document)
            explained[key].add(
                AssertionStatus.UNVERIFIED
                if finding.kind == ArchitectureFindingKind.UNVERIFIED
                else AssertionStatus.MISMATCHED
            )

        for key, receipt in receipts.items():
            if key in gaps:
                continue
            statuses = explained[key]
            if not statuses and receipt.status == AssertionStatus.UNVERIFIED:
                gaps[key] = UnverifiedReason.RULE_PRECONDITION_UNPROVEN
                continue
            expected = AssertionStatus.VERIFIED
            if AssertionStatus.MISMATCHED in statuses:
                expected = AssertionStatus.MISMATCHED
            elif AssertionStatus.UNVERIFIED in statuses:
                expected = AssertionStatus.UNVERIFIED
            if receipt.status != expected:
                gaps[key] = UnverifiedReason.CONFLICTING_RECEIPTS

        empty = EvidenceContext(inputs).provenance((), ())
        for key, reason in gaps.items():
            provenance = receipts[key].provenance if reason == UnverifiedReason.RULE_PRECONDITION_UNPROVEN else empty
            findings.append(
                ArchitectureFindingDocument(
                    ArchitectureUnverifiedFinding(
                        assertion_reference=key.assertion_reference,
                        coordinate=key.coordinate,
                        provenance=provenance,
                        observations=provenance.source_evidence,
                        reason=reason,
                        detail="Each mandatory facet requires exactly one current, consistent receipt.",
                    )
                )
            )
            if key in required:
                receipts[key] = AssertionReceipt(
                    assertion_reference=key.assertion_reference,
                    coordinate=key.coordinate,
                    status=AssertionStatus.UNVERIFIED,
                    provenance=provenance,
                )
        return StructuralEvaluation(
            receipts=tuple(sorted(receipts.values(), key=AssertionReceipt.model_dump_json)),
            findings=tuple(sorted(findings, key=ArchitectureFindingDocument.model_dump_json)),
        )

    def supported(
        self, receipt: AssertionReceipt, inputs: ConformanceInputRevision, captures: dict[str, SourceCaptureRevision]
    ) -> bool:
        origin = receipt.provenance
        if not self.current(origin, inputs, captures, ()):
            return False
        if receipt.status == AssertionStatus.VERIFIED and not set(origin.profiles).issubset(inputs.runtime.profiles):
            return False
        if receipt.assertion_reference.root.kind == ArchitectureAssertionKind.COVERAGE:
            return True
        if receipt.status == AssertionStatus.VERIFIED and not origin.source_evidence:
            return False
        return all(reference.coordinate == receipt.coordinate for reference in origin.source_evidence)

    def current(
        self,
        origin: CorrespondenceProvenance,
        inputs: ConformanceInputRevision,
        captures: dict[str, SourceCaptureRevision],
        additional: tuple[EvidenceReference, ...],
    ) -> bool:
        if origin.inputs != inputs:
            return False
        for reference in (*origin.source_evidence, *additional):
            scope = reference.coordinate.scope.root
            if scope.kind == ObservationScopeKind.FILESYSTEMSCOPE:
                if reference.capture_digest != inputs.filesystem_digest:
                    return False
            elif scope.scope_key not in captures:
                return False
            else:
                capture = captures[scope.scope_key]
                if reference.capture_digest != capture.digest or capture.profile not in origin.profiles:
                    return False
        return True
