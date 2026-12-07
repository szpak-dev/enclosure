from dataclasses import dataclass
from enum import IntEnum


class ManifestCacheLimit(IntEnum):
    PUBLICATIONS = 32


@dataclass(frozen=True)
class ManifestCompilationKey:
    project_id: str
    publication_id: str
    publication_version: int
    publication_revision: str
