from dataclasses import dataclass
from hashlib import sha256

from wireup import injectable

from ....shared.contracts.manifest import ArchitectureManifestContent


@injectable
@dataclass(frozen=True)
class ArchitectureManifestIdentity:
    def digest(self, manifest: ArchitectureManifestContent) -> str:
        return sha256(manifest.model_dump_json().encode("utf-8")).hexdigest()
