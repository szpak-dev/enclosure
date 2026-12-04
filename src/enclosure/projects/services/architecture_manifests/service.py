from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.identity import DigestAlgorithm, StructuralDocumentVersion
from ....shared.contracts.manifest import ArchitectureContractManifest, ArchitectureManifestContent
from ..architecture_contracts.service import ArchitectureContractsService
from .compiler import ArchitectureContractCompiler
from .identity import ArchitectureManifestIdentity


@injectable
@dataclass(frozen=True)
class ArchitectureManifestService:
    contracts: ArchitectureContractsService
    compiler: ArchitectureContractCompiler
    identity: ArchitectureManifestIdentity

    def compile(self, project_id: str, publication_id: str) -> ArchitectureContractManifest:
        publication = self.contracts.get(project_id, publication_id)
        content = ArchitectureManifestContent(
            schema_version=StructuralDocumentVersion.UNIVERSAL_V1,
            project_id=publication.project_id,
            publication_id=publication.id,
            publication_version=publication.version,
            publication_revision=publication.revision,
            units=self.compiler.compile(publication.units),
            digest_algorithm=DigestAlgorithm.SHA256,
        )
        return ArchitectureContractManifest(
            schema_version=content.schema_version,
            project_id=content.project_id,
            publication_id=content.publication_id,
            publication_version=content.publication_version,
            publication_revision=content.publication_revision,
            units=content.units,
            digest_algorithm=content.digest_algorithm,
            digest=self.identity.digest(content),
        )

    def compile_current(self, project_id: str) -> ArchitectureContractManifest:
        return self.compile(project_id, self.contracts.current(project_id).id)
