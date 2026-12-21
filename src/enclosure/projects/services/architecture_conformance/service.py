from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.comparison import ArchitectureComparison
from ....shared.contracts.configuration import CorrespondenceConfiguration
from ....shared.contracts.evidence import ProjectionResult, SourceEvidence
from ....shared.contracts.manifest import ArchitectureContractManifest
from ..architecture_manifests.comparison.comparator import ArchitectureContractComparator
from ..architecture_manifests.comparison.model import ArchitectureUnitEvaluation
from .correspondence.projection.service import ArchitectureProjectionService


@injectable
@dataclass(frozen=True)
class ArchitectureConformanceService:
    comparator: ArchitectureContractComparator
    projection: ArchitectureProjectionService

    def compare(self, manifest: ArchitectureContractManifest, observation: SourceEvidence) -> ArchitectureComparison:
        projections: dict[CorrespondenceConfiguration, ProjectionResult] = {}
        evaluations: list[ArchitectureUnitEvaluation] = []
        for unit in manifest.units:
            if unit.correspondence not in projections:
                projections[unit.correspondence] = self.projection.project(unit, observation)
            evaluations.append(
                self.comparator.evaluate(
                    unit,
                    manifest.inventory,
                    observation,
                    projections[unit.correspondence],
                )
            )
        return self.comparator.compare(manifest, observation, tuple(evaluations))
