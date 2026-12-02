import json
from dataclasses import dataclass
from hashlib import sha256

from wireup import injectable

from .model import ArchitectureContractManifest


@injectable
@dataclass(frozen=True)
class ArchitectureManifestIdentity:
    def digest(self, manifest: ArchitectureContractManifest) -> str:
        canonical = json.dumps(
            manifest.model_dump(mode="json", exclude={"digest"}),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        return sha256(canonical.encode("utf-8")).hexdigest()
