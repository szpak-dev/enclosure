from pydantic import BaseModel, ConfigDict, Field

from ..architecture_contracts.model import (
    ArchitectureClassPlacement,
    ArchitectureContractCoverage,
    ArchitectureContractExclusionContract,
)
from .assertions.model import ArchitectureAssertionDocument


class ArchitectureDiagramRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    diagram_revision: int = Field(description="Exact accepted revision of the source diagram.")


class ArchitectureContractManifestUnit(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(description="Stable contract-unit identifier within the publication.")
    source_root: str = Field(description="Normalized project-relative source root governed by the unit.")
    coverage: ArchitectureContractCoverage = Field(
        description="Whether comparison verifies declared elements only or also rejects undeclared files and classes."
    )
    diagram_revisions: tuple[ArchitectureDiagramRevision, ...] = Field(
        description="Exact diagram revisions compiled into this contract unit."
    )
    placements: tuple[ArchitectureClassPlacement, ...] = Field(
        description="Accepted explicit mappings from class elements to file elements."
    )
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Unit-relative paths excluded from coverage with their accepted rationale."
    )
    assertions: tuple[ArchitectureAssertionDocument, ...] = Field(
        description="Typed file, class, property, and method assertions compiled from accepted diagrams."
    )


class ArchitectureContractManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = Field(description="Version of the typed manifest or comparison serialization contract.")
    project_id: str = Field(description="Project that owns the accepted architecture publication.")
    publication_id: str = Field(description="Immutable architecture publication from which the manifest was compiled.")
    publication_version: int = Field(description="Monotonically increasing architecture publication version.")
    publication_revision: str = Field(description="Canonical revision of the accepted architecture publication.")
    units: tuple[ArchitectureContractManifestUnit, ...] = Field(
        description="Compiled contract units with exact placements and structural assertions."
    )
    digest_algorithm: str = Field(description="Algorithm used to compute the canonical content digest.")
    digest: str = Field(description="Digest of the canonical typed document, excluding the digest field itself.")
