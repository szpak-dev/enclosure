from dataclasses import dataclass

from wireup import injectable

from .....contracts.correspondence import CorrespondenceContext
from .....contracts.evidence import ProjectionResult, SourceEvidence
from .....contracts.manifest import ArchitectureContractManifest
from ..catalogue.service import CorrespondenceCatalogue
from .interface import SourceProjector


@injectable
@dataclass(frozen=True)
class ArchitectureProjectionService:
    projector: SourceProjector
    catalogue: CorrespondenceCatalogue

    def project(self, manifest: ArchitectureContractManifest, evidence: SourceEvidence) -> ProjectionResult:
        results: list[ProjectionResult] = []
        contexts: set[CorrespondenceContext] = set()
        for unit in manifest.units:
            for scope in unit.correspondence.scopes:
                context = CorrespondenceContext(
                    configuration_digest=unit.correspondence.digest,
                    scope=scope,
                    model=unit.authoring.model,
                    profile=scope.profile,
                    nominal_bindings=unit.correspondence.nominal_bindings,
                )
                if context not in contexts:
                    contexts.add(context)
                    results.append(self.projector.project(evidence, context))
        return ProjectionResult(
            inputs=evidence.inputs,
            established=tuple(item for result in results for item in result.established),
            unresolved=tuple(item for result in results for item in result.unresolved),
            inventories=tuple(item for result in results for item in result.inventories),
        )
