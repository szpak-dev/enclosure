from dataclasses import dataclass

from wireup import injectable

from ......shared.contracts.correspondence import CorrespondenceContext
from ......shared.contracts.evidence import ProjectionResult, SourceEvidence
from ......shared.contracts.manifest import ArchitectureContractManifestUnit
from .interface import SourceProjector


@injectable
@dataclass(frozen=True)
class ArchitectureProjectionService:
    projector: SourceProjector

    def project(self, unit: ArchitectureContractManifestUnit, evidence: SourceEvidence) -> ProjectionResult:
        results: list[ProjectionResult] = []
        for scope in unit.correspondence.scopes:
            context = CorrespondenceContext(
                configuration_digest=unit.correspondence.digest,
                scope=scope,
                model=unit.authoring.model,
                profile=scope.profile,
                nominal_bindings=unit.correspondence.nominal_bindings,
            )
            results.append(self.projector.project(evidence, context))
        return ProjectionResult(
            inputs=evidence.inputs,
            established=tuple(item for result in results for item in result.established),
            unresolved=tuple(item for result in results for item in result.unresolved),
            inventories=tuple(item for result in results for item in result.inventories),
        )
