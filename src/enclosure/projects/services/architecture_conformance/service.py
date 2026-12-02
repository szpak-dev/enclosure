from dataclasses import dataclass

from wireup import injectable

from ..architecture_manifests.comparison.comparator import ArchitectureContractComparator
from ..architecture_manifests.comparison.model import ArchitectureComparison
from ..architecture_manifests.model import ArchitectureContractManifest
from ..reports.model import ArchitectureCodeMapObservation


@injectable
@dataclass(frozen=True)
class ArchitectureConformanceService:
    comparator: ArchitectureContractComparator

    def compare(
        self, manifest: ArchitectureContractManifest, observation: ArchitectureCodeMapObservation
    ) -> ArchitectureComparison:
        return self.comparator.compare(manifest, observation)
