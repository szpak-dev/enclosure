from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.manifest import ArchitectureContractManifest
from ..architecture_contracts.service import ArchitectureContractsService
from .compilation import ArchitectureManifestCompilation


@injectable
@dataclass(frozen=True)
class ArchitectureManifestService:
    contracts: ArchitectureContractsService
    compilation: ArchitectureManifestCompilation

    def compile(self, project_id: str, publication_id: str) -> ArchitectureContractManifest:
        publication = self.contracts.get(project_id, publication_id)
        return self.compilation.compile(publication)

    def compile_current(self, project_id: str) -> ArchitectureContractManifest:
        return self.compile(project_id, self.contracts.current(project_id).id)
