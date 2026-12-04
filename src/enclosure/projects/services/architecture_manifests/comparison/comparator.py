from dataclasses import dataclass

from wireup import injectable

from ....contracts.comparison import (
    ArchitectureComparison,
    ArchitectureComparisonConclusion,
    ArchitectureComparisonContent,
    ArchitectureFindingKind,
    AssertionScopeSummary,
    ExcludedCharacteristic,
)
from ....contracts.evidence import FilesystemObservation, ProjectionResult
from ....contracts.identity import DigestAlgorithm, StructuralDocumentVersion
from ....contracts.manifest import ArchitectureContractManifest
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

    def compare(
        self, manifest: ArchitectureContractManifest, filesystem: FilesystemObservation, projection: ProjectionResult
    ) -> ArchitectureComparison:
        bindings = self.bindings.resolve(manifest, filesystem, projection)
        evaluations = (
            self.signatures.compare(manifest, bindings, projection),
            self.observation_coverage.evaluate(manifest, bindings, projection),
            self.contract_coverage.compare(manifest, filesystem, projection),
        )
        findings = tuple(
            sorted(
                (*bindings.findings, *(finding for result in evaluations for finding in result.findings)),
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
            inputs=projection.inputs,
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
