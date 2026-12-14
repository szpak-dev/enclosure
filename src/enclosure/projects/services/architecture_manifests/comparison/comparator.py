from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.comparison import (
    ArchitectureComparison,
    ArchitectureComparisonConclusion,
    ArchitectureComparisonContent,
    ArchitectureFindingKind,
    AssertionScopeSummary,
    ExcludedCharacteristic,
    StructuralEvaluation,
)
from .....shared.contracts.evidence import FilesystemObservation, ProjectionResult, SourceEvidence
from .....shared.contracts.identity import ConformanceInputRevision, DigestAlgorithm, StructuralDocumentVersion
from .....shared.contracts.manifest import ArchitectureContractManifest, ArchitectureContractManifestUnit
from ..bindings.resolver import ArchitectureBindingResolver
from .contract_coverage import ArchitectureContractCoverageEvaluator
from .identity import ArchitectureComparisonIdentity
from .observation_coverage import ArchitectureObservationCoverageEvaluator
from .signatures import ArchitectureSignatureComparator


@injectable
@dataclass(frozen=True)
class ArchitectureContractComparator:
    bindings: ArchitectureBindingResolver
    signatures: ArchitectureSignatureComparator
    observation_coverage: ArchitectureObservationCoverageEvaluator
    contract_coverage: ArchitectureContractCoverageEvaluator
    identity: ArchitectureComparisonIdentity

    def evaluate(
        self,
        unit: ArchitectureContractManifestUnit,
        filesystem: FilesystemObservation,
        projection: ProjectionResult,
        evidence: SourceEvidence,
    ) -> StructuralEvaluation:
        bindings = self.bindings.resolve(unit, filesystem, projection)
        evaluations = (
            self.signatures.compare(unit, bindings, projection),
            self.observation_coverage.evaluate(unit, bindings, projection),
            self.contract_coverage.compare(unit, filesystem, projection, bindings, evidence),
        )
        return StructuralEvaluation(
            receipts=tuple(receipt for result in evaluations for receipt in result.receipts),
            findings=(*bindings.findings, *(finding for result in evaluations for finding in result.findings)),
        )

    def compare(
        self,
        manifest: ArchitectureContractManifest,
        inputs: ConformanceInputRevision,
        evaluations: tuple[StructuralEvaluation, ...],
    ) -> ArchitectureComparison:
        findings = tuple(
            sorted(
                (finding for result in evaluations for finding in result.findings),
                key=lambda finding: finding.model_dump_json(),
            )
        )
        receipts = tuple(
            sorted(
                (receipt for result in evaluations for receipt in result.receipts),
                key=lambda receipt: receipt.model_dump_json(),
            )
        )
        unverified_count = sum(finding.root.kind == ArchitectureFindingKind.UNVERIFIED for finding in findings)
        failed_count = len(findings) - unverified_count
        conclusion = (
            ArchitectureComparisonConclusion.DOES_NOT_CONFORM
            if failed_count
            else ArchitectureComparisonConclusion.UNVERIFIED
            if unverified_count
            else ArchitectureComparisonConclusion.CONFORMS
        )
        content = ArchitectureComparisonContent(
            schema_version=StructuralDocumentVersion.UNIVERSAL_V1,
            inputs=inputs,
            conclusion=conclusion,
            receipts=receipts,
            findings=findings,
            scope=AssertionScopeSummary(
                omitted_assertions=self.signatures.omitted(manifest),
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
