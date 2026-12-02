import json
from dataclasses import dataclass
from hashlib import sha256

from wireup import injectable

from .model import ArchitectureComparison


@injectable
@dataclass(frozen=True)
class ArchitectureComparisonIdentity:
    def digest(self, comparison: ArchitectureComparison) -> str:
        canonical = json.dumps(
            comparison.model_dump(mode="json", exclude={"digest"}),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        return sha256(canonical.encode("utf-8")).hexdigest()
