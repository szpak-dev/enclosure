from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.comparison import ArchitectureComparison, StructuralEvaluation
from ....shared.contracts.configuration import CorrespondenceConfiguration
from ....shared.contracts.evidence import ProjectionResult, SourceEvidence
from ....shared.contracts.manifest import ArchitectureContractManifest
from ..architecture_manifests.comparison.comparator import ArchitectureContractComparator
from .correspondence.projection.service import ArchitectureProjectionService


@injectable
@dataclass(frozen=True)
class ArchitectureConformanceService:
    comparator: ArchitectureContractComparator
    projection: ArchitectureProjectionService

    def compare(self, manifest: ArchitectureContractManifest, observation: SourceEvidence) -> ArchitectureComparison:
        projections: dict[CorrespondenceConfiguration, ProjectionResult] = {}
        evaluations: list[StructuralEvaluation] = []
        for unit in manifest.units:
            if unit.correspondence not in projections:
                projections[unit.correspondence] = self.projection.project(unit, observation)
            evaluations.append(
                self.comparator.evaluate(
                    unit,
                    observation.filesystems_by_scope[unit.file_scope],
                    projections[unit.correspondence],
                    observation,
                )
            )
        return self.comparator.compare(manifest, observation.inputs, tuple(evaluations))
