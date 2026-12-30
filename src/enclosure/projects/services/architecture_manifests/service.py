from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.manifest import ArchitectureContractManifest
from ....shared.contracts.operating import OperatingContractReference, OperatingContractReferenceKind
from ...errors import ProjectsError
from ..architecture_contracts.service import ArchitectureContractsService
from ..contracts.model import ConfiguredOperatingContractBinding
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

    def accepted_references(
        self, binding: ConfiguredOperatingContractBinding
    ) -> tuple[OperatingContractReference, ...]:
        references = tuple(
            reference
            for reference in binding.effective_revision.references
            if reference.kind == OperatingContractReferenceKind.ARCHITECTURE
            and reference.authority == f"project:{binding.project_id}:architecture-contract"
        )
        if len(references) > 1:
            raise ProjectsError("Project health requires exactly one accepted architecture contract.")
        return references

    def accepted(self, binding: ConfiguredOperatingContractBinding) -> ArchitectureContractManifest | None:
        references = self.accepted_references(binding)
        if not references:
            return None
        reference = references[0]
        manifest = self.compile(binding.project_id, reference.id)
        if manifest.publication_revision != reference.revision:
            raise ProjectsError("The accepted architecture contract revision has drifted.")
        return manifest
