from collections import OrderedDict
from dataclasses import dataclass, field
from threading import RLock

from wireup import injectable

from ....shared.contracts.architecture import ArchitectureContractPublication
from ....shared.contracts.identity import DigestAlgorithm, StructuralDocumentVersion
from ....shared.contracts.manifest import (
    ArchitectureContractManifest,
    ArchitectureContractManifestUnit,
    ArchitectureManifestContent,
)
from .compiler import ArchitectureContractCompiler
from .identity import ArchitectureManifestIdentity
from .model import ManifestCacheLimit, ManifestCompilationKey


@injectable
@dataclass(frozen=True)
class ArchitectureManifestCompilation:
    compiler: ArchitectureContractCompiler
    identity: ArchitectureManifestIdentity
    _manifests: OrderedDict[ManifestCompilationKey, ArchitectureContractManifest] = field(
        default_factory=OrderedDict, init=False, repr=False, compare=False
    )
    _lock: RLock = field(default_factory=RLock, init=False, repr=False, compare=False)

    def compile(self, publication: ArchitectureContractPublication) -> ArchitectureContractManifest:
        key = ManifestCompilationKey(
            project_id=publication.project_id,
            publication_id=publication.id,
            publication_version=publication.version,
            publication_revision=publication.revision,
        )
        with self._lock:
            if key in self._manifests:
                self._manifests.move_to_end(key)
                return self._manifests[key]
            manifest = self.assemble(publication, self.compiler.compile(publication.units))
            self._manifests[key] = manifest
            if len(self._manifests) > ManifestCacheLimit.PUBLICATIONS:
                self._manifests.popitem(last=False)
            return manifest

    def assemble(
        self, publication: ArchitectureContractPublication, units: tuple[ArchitectureContractManifestUnit, ...]
    ) -> ArchitectureContractManifest:
        content = ArchitectureManifestContent(
            schema_version=StructuralDocumentVersion.UNIVERSAL_V2,
            project_id=publication.project_id,
            publication_id=publication.id,
            publication_version=publication.version,
            publication_revision=publication.revision,
            inventory=publication.inventory,
            units=units,
            digest_algorithm=DigestAlgorithm.SHA256,
        )
        return ArchitectureContractManifest(
            schema_version=content.schema_version,
            project_id=content.project_id,
            publication_id=content.publication_id,
            publication_version=content.publication_version,
            publication_revision=content.publication_revision,
            inventory=content.inventory,
            units=content.units,
            digest_algorithm=content.digest_algorithm,
            digest=self.identity.digest(content),
        )
