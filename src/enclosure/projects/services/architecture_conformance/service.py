from dataclasses import dataclass

from wireup import injectable

from ...contracts.comparison import ArchitectureComparison
from ...contracts.evidence import SourceEvidence
from ...contracts.manifest import ArchitectureContractManifest
from ..architecture_manifests.comparison.comparator import ArchitectureContractComparator
from .correspondence.projection.service import ArchitectureProjectionService


@injectable
@dataclass(frozen=True)
class ArchitectureConformanceService:
    comparator: ArchitectureContractComparator
    projection: ArchitectureProjectionService

    def compare(self, manifest: ArchitectureContractManifest, observation: SourceEvidence) -> ArchitectureComparison:
        return self.comparator.compare(manifest, observation.filesystem, self.projection.project(manifest, observation))
