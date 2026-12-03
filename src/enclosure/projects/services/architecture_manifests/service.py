from dataclasses import dataclass

from wireup import injectable

from ..architecture_contracts.service import ArchitectureContractsService
from .compiler import ArchitectureContractCompiler
from .identity import ArchitectureManifestIdentity
from .model import ArchitectureContractManifest


@injectable
@dataclass(frozen=True)
class ArchitectureManifestService:
    contracts: ArchitectureContractsService
    compiler: ArchitectureContractCompiler
    identity: ArchitectureManifestIdentity

    def compile(self, project_id: str, publication_id: str) -> ArchitectureContractManifest:
        publication = self.contracts.get(project_id, publication_id)
        manifest = ArchitectureContractManifest(
            schema_version=5,
            project_id=publication.project_id,
            publication_id=publication.id,
            publication_version=publication.version,
            publication_revision=publication.revision,
            units=self.compiler.compile(publication.units),
            digest_algorithm="sha256",
            digest="",
        )
        return manifest.model_copy(update={"digest": self.identity.digest(manifest)})

    def compile_current(self, project_id: str) -> ArchitectureContractManifest:
        return self.compile(project_id, self.contracts.current(project_id).id)
