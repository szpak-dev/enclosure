from pydantic import BaseModel, ConfigDict

from ..architecture_contracts.model import (
    ArchitectureClassPlacement,
    ArchitectureContractCoverage,
    ArchitectureContractExclusionContract,
)
from .assertions.model import ArchitectureAssertionDocument


class ArchitectureDiagramRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    diagram_id: str
    diagram_revision: int


class ArchitectureContractManifestUnit(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str
    source_root: str
    coverage: ArchitectureContractCoverage
    diagram_revisions: tuple[ArchitectureDiagramRevision, ...]
    placements: tuple[ArchitectureClassPlacement, ...]
    exclusions: tuple[ArchitectureContractExclusionContract, ...]
    assertions: tuple[ArchitectureAssertionDocument, ...]


class ArchitectureContractManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int
    project_id: str
    publication_id: str
    publication_version: int
    publication_revision: str
    units: tuple[ArchitectureContractManifestUnit, ...]
    digest_algorithm: str
    digest: str
