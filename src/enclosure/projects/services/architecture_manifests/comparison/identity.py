from dataclasses import dataclass
from hashlib import sha256

from wireup import injectable

from .....shared.contracts.comparison import ArchitectureComparisonContent


@injectable
@dataclass(frozen=True)
class ArchitectureComparisonIdentity:
    def digest(self, comparison: ArchitectureComparisonContent) -> str:
        return sha256(comparison.model_dump_json().encode("utf-8")).hexdigest()
