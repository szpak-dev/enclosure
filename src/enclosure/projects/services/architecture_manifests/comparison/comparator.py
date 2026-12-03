from dataclasses import dataclass

from wireup import injectable

from ...reports.model import ArchitectureCodeMapObservation
from ..bindings.resolver import ArchitectureBindingResolver
from ..model import ArchitectureContractManifest
from .contract_coverage import ArchitectureContractCoverageEvaluator
from .identity import ArchitectureComparisonIdentity
from .model import ArchitectureComparison, ArchitectureComparisonConclusion, ArchitectureFindingKind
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
        self, manifest: ArchitectureContractManifest, observation: ArchitectureCodeMapObservation
    ) -> ArchitectureComparison:
        bindings = self.bindings.resolve(manifest, observation)
        findings = tuple(
            sorted(
                (
                    *bindings.findings,
                    *self.signatures.compare(manifest, bindings),
                    *self.observation_coverage.evaluate(manifest, bindings, observation),
                    *self.contract_coverage.compare(manifest, observation),
                ),
                key=lambda finding: finding.model_dump_json(),
            )
        )
        unverified_count = sum(
            finding.root.kind
            in (
                ArchitectureFindingKind.UNVERIFIED,
                ArchitectureFindingKind.UNSUPPORTED_TYPE,
                ArchitectureFindingKind.UNVERIFIED_INVENTORY,
                ArchitectureFindingKind.UNSUPPORTED_PARAMETER,
            )
            for finding in findings
        )
        failed_count = len(findings) - unverified_count
        conclusion = (
            ArchitectureComparisonConclusion.DOES_NOT_CONFORM
            if failed_count
            else ArchitectureComparisonConclusion.UNVERIFIED
            if unverified_count
            else ArchitectureComparisonConclusion.CONFORMS
        )
        comparison = ArchitectureComparison(
            schema_version=5,
            contract_digest=manifest.digest,
            source_digest=observation.source_digest,
            conclusion=conclusion,
            findings=findings,
            digest_algorithm="sha256",
            digest="",
            failed_count=failed_count,
            unverified_count=unverified_count,
        )
        return comparison.model_copy(update={"digest": self.identity.digest(comparison)})
