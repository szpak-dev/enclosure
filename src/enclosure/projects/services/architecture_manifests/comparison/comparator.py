from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureInventory
from .....shared.contracts.comparison import (
    ArchitectureComparison,
    ArchitectureComparisonConclusion,
    ArchitectureComparisonContent,
    ArchitectureFindingKind,
    AssertionScopeSummary,
    AssertionStatus,
    ExcludedCharacteristic,
    StructuralEvaluation,
)
from .....shared.contracts.evidence import ProjectionResult, SourceEvidence
from .....shared.contracts.identity import DigestAlgorithm, StructuralDocumentVersion
from .....shared.contracts.manifest import ArchitectureContractManifest, ArchitectureContractManifestUnit
from ..bindings.resolver import ArchitectureBindingResolver
from .contract_coverage import ArchitectureContractCoverageEvaluator
from .identity import ArchitectureComparisonIdentity
from .model import ArchitectureUnitEvaluation
from .observation_coverage import ArchitectureObservationCoverageEvaluator
from .receipts import ReceiptReconciler
from .signatures import ArchitectureSignatureComparator


@injectable
@dataclass(frozen=True)
class ArchitectureContractComparator:
    bindings: ArchitectureBindingResolver
    signatures: ArchitectureSignatureComparator
    observation_coverage: ArchitectureObservationCoverageEvaluator
    contract_coverage: ArchitectureContractCoverageEvaluator
    identity: ArchitectureComparisonIdentity
    receipts: ReceiptReconciler

    def evaluate(
        self,
        unit: ArchitectureContractManifestUnit,
        inventory: ArchitectureInventory,
        evidence: SourceEvidence,
        projection: ProjectionResult,
    ) -> ArchitectureUnitEvaluation:
        bindings = self.bindings.resolve(unit, inventory, evidence, projection)
        evaluations = (
            self.signatures.compare(unit, bindings, projection),
            self.observation_coverage.evaluate(unit, bindings, projection),
        )
        result = StructuralEvaluation(
            receipts=tuple(receipt for result in evaluations for receipt in result.receipts),
            findings=(*bindings.findings, *(finding for result in evaluations for finding in result.findings)),
        )

        return ArchitectureUnitEvaluation(bindings=bindings, projection=projection, result=result)

    def compare(
        self,
        manifest: ArchitectureContractManifest,
        evidence: SourceEvidence,
        evaluations: tuple[ArchitectureUnitEvaluation, ...],
    ) -> ArchitectureComparison:
        coverage = self.contract_coverage.compare(manifest, evidence, evaluations)
        results = (*(evaluation.result for evaluation in evaluations), coverage.result)
        reconciled = self.receipts.reconcile(
            manifest,
            evidence.inputs,
            StructuralEvaluation(
                receipts=tuple(receipt for result in results for receipt in result.receipts),
                findings=tuple(finding for result in results for finding in result.findings),
            ),
        )
        findings = reconciled.findings
        receipts = reconciled.receipts
        unverified_count = sum(finding.root.kind == ArchitectureFindingKind.UNVERIFIED for finding in findings)
        failed_count = len(findings) - unverified_count
        content = ArchitectureComparisonContent(
            schema_version=StructuralDocumentVersion.UNIVERSAL_V2,
            inputs=evidence.inputs,
            conclusion=self.conclusion(reconciled),
            receipts=receipts,
            findings=findings,
            scope=AssertionScopeSummary(
                inventory=manifest.inventory,
                inventory_counts=coverage.counts,
                omitted_assertions=self.receipts.requirements.omitted(manifest),
                excluded_characteristics=frozenset(ExcludedCharacteristic),
            ),
            digest_algorithm=DigestAlgorithm.SHA256,
            failed_count=failed_count,
            unverified_count=unverified_count,
        )
        return ArchitectureComparison(
            schema_version=content.schema_version,
            inputs=content.inputs,
            conclusion=content.conclusion,
            receipts=content.receipts,
            findings=content.findings,
            scope=content.scope,
            digest_algorithm=content.digest_algorithm,
            failed_count=content.failed_count,
            unverified_count=content.unverified_count,
            digest=self.identity.digest(content),
        )

    def conclusion(self, reconciled: StructuralEvaluation) -> ArchitectureComparisonConclusion:
        if any(finding.root.kind != ArchitectureFindingKind.UNVERIFIED for finding in reconciled.findings):
            return ArchitectureComparisonConclusion.DOES_NOT_CONFORM
        statuses = {receipt.status for receipt in reconciled.receipts}
        if AssertionStatus.MISMATCHED in statuses:
            return ArchitectureComparisonConclusion.DOES_NOT_CONFORM
        if reconciled.findings or statuses != {AssertionStatus.VERIFIED}:
            return ArchitectureComparisonConclusion.UNVERIFIED
        return ArchitectureComparisonConclusion.CONFORMS
