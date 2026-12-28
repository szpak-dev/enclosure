from enum import IntEnum, StrEnum
from functools import cached_property
from pathlib import PurePosixPath
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, field_serializer, model_validator

from .authoring import DiagramAuthoringContext
from .configuration import CorrespondenceConfiguration
from .correspondence import SourceScanPolicy
from .errors import ArchitectureContractError
from .path import RelativeSourcePath
from .selection import OmittedDiagramFacet
from .universal import StructuralDiagramKind


class ArchitecturePublicationVersion(IntEnum):
    UNIVERSAL_V1 = 4
    UNIVERSAL_V2 = 5


class ArchitectureClassPlacement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    class_diagram_id: str = Field(description="Accepted ClassDiagram containing the placed class.")
    class_element_id: str = Field(description="Exact class element identifier within the accepted ClassDiagram.")
    tree_diagram_id: str = Field(description="Accepted TreeView containing the destination file.")
    file_element_id: str = Field(description="Exact file element identifier within the accepted TreeView.")
    scope_key: str = Field(min_length=1, description="Published language scope owning this source declaration.")
    source_owner: tuple[str, ...] = Field(
        description="Exact lexical owner chain enclosing the source class.",
        json_schema_extra={"items": {"type": "string", "pattern": r"^\S(?:[\s\S]*\S)?$"}},
    )

    @model_validator(mode="after")
    def validate_owners(self) -> Self:
        if any(not owner or owner != owner.strip() for owner in self.source_owner):
            raise ValueError("Source owner names must be nonempty and have no surrounding whitespace.")
        return self


class ArchitectureContractCoverage(StrEnum):
    CLOSED = "closed"
    DECLARED = "declared"


class ArchitectureContractDiagramInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    diagram_id: str = Field(description="Identifier of the accepted structural diagram.")
    expected_revision: int = Field(description="Exact diagram revision accepted for publication.")
    kind: StructuralDiagramKind = Field(description="Structural diagram kind.")


class ArchitectureContractExclusionContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: RelativeSourcePath = Field(description="Workspace-relative file or subtree excluded from coverage.")
    reason: str = Field(pattern=r"^\S(?:[\s\S]*\S)?$", description="Reason for excluding this path from coverage.")


class ArchitectureInventoryRoot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(
        pattern=r"^\S(?:[\s\S]*\S)?$", description="Unique key identifying this root in coverage receipts."
    )
    source_root: RelativeSourcePath = Field(description="Workspace-relative root of one independent file observation.")
    scope_keys: frozenset[str] = Field(
        min_length=1, description="Language scopes responsible for declarations under this root."
    )

    @model_validator(mode="after")
    def validate_keys(self) -> Self:
        if "" in self.scope_keys:
            raise ValueError("Scope keys must be nonempty.")
        return self

    @field_serializer("scope_keys")
    def ordered_scopes(self, values: frozenset[str]) -> tuple[str, ...]:
        return tuple(sorted(values))


class ArchitectureDirectoryExclusion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[^/\\\x00]+$", description="Exact directory segment excluded after observation.")
    reason: str = Field(pattern=r"^\S(?:[\s\S]*\S)?$", description="Reason for excluding directories with this name.")


class ArchitectureInventoryAsset(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: RelativeSourcePath = Field(description="Exact workspace-relative asset subject to file checks.")
    reason: str = Field(
        pattern=r"^\S(?:[\s\S]*\S)?$", description="Why no declaration inventory is expected for this asset."
    )


class ArchitectureInventory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    coverage: ArchitectureContractCoverage = Field(
        description="Declared-only or closed coverage across all diagram units."
    )
    roots: tuple[ArchitectureInventoryRoot, ...] = Field(
        min_length=1, description="Disjoint workspace roots governed by the publication."
    )
    file_scan_policy: SourceScanPolicy = Field(
        description="Language-independent Modwire traversal policy for every root."
    )
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Workspace-relative path exclusions with their reasons."
    )
    excluded_directories: tuple[ArchitectureDirectoryExclusion, ...] = Field(
        description="Directory names excluded after capture with their reasons."
    )
    file_only: tuple[ArchitectureInventoryAsset, ...] = Field(
        description="Explicit assets that still require file coverage."
    )

    @cached_property
    def roots_by_path(self) -> dict[PurePosixPath, ArchitectureInventoryRoot]:
        return {PurePosixPath(root.source_root.root): root for root in self.roots}

    @cached_property
    def directory_names(self) -> frozenset[str]:
        return frozenset(item.name for item in self.excluded_directories)

    @cached_property
    def asset_paths(self) -> frozenset[RelativeSourcePath]:
        return frozenset(item.path for item in self.file_only)

    def root_for(self, path: RelativeSourcePath) -> ArchitectureInventoryRoot:
        location = PurePosixPath(path.root)
        for ancestor in (location, *location.parents):
            if ancestor in self.roots_by_path:
                return self.roots_by_path[ancestor]
        raise ArchitectureContractError(f"Path {path.root!r} is outside the publication inventory.")

    def excludes(self, path: RelativeSourcePath) -> bool:
        return not self.directory_names.isdisjoint(PurePosixPath(path.root).parent.parts) or any(
            path.is_within(item.path) for item in self.exclusions
        )

    def is_file_only(self, path: RelativeSourcePath) -> bool:
        return path in self.asset_paths


class ArchitectureContractUnitInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(pattern=r"^\S(?:[\s\S]*\S)?$", description="Unique normalized contract unit key.")
    diagram_set_id: str = Field(pattern=r"^\S(?:[\s\S]*\S)?$", description="Diagram set governed by this unit.")
    source_root: RelativeSourcePath = Field(
        description="Workspace-relative base for resolving this unit’s TreeView paths."
    )
    diagrams: tuple[ArchitectureContractDiagramInput, ...] = Field(
        min_length=1, description="Exact diagram revisions comprising this unit."
    )
    placements: tuple[ArchitectureClassPlacement, ...] = Field(
        description="Explicit class-view to file and source-scope bindings."
    )
    correspondence: CorrespondenceConfiguration = Field(
        description="Pinned language scopes and correspondence configuration."
    )
    authoring: DiagramAuthoringContext = Field(description="Exact universal model and depiction bindings to archive.")
    omitted_facets: tuple[OmittedDiagramFacet, ...] = Field(
        description="Explicit revision-scoped omissions with reasons."
    )


class ArchitectureContractDiagramContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    diagram_id: str = Field(description="Identifier of the accepted structural diagram.")
    diagram_revision: int = Field(description="Archived accepted diagram revision.")
    kind: StructuralDiagramKind = Field(description="Structural diagram kind.")
    snapshot_version: int = Field(description="Producer snapshot schema version.")
    registry_fingerprint: str = Field(description="Producer registry fingerprint for the archived snapshot.")
    snapshot_digest: str = Field(description="Canonical digest of the archived diagram snapshot.")
    snapshot: dict[str, JsonValue] = Field(description="Immutable canonical diagram snapshot.")


class ArchitectureContractUnitContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(description="Stable contract-unit identifier within this publication.")
    diagram_set_id: str = Field(description="Diagram set containing the accepted views.")
    source_root: RelativeSourcePath = Field(
        description="Workspace-relative base for resolving this unit’s TreeView paths."
    )
    diagrams: tuple[ArchitectureContractDiagramContract, ...] = Field(
        min_length=1, description="Exact diagram revisions comprising this unit."
    )
    placements: tuple[ArchitectureClassPlacement, ...] = Field(
        description="Explicit class-view to file and source-scope bindings."
    )
    correspondence: CorrespondenceConfiguration = Field(
        description="Pinned language scopes and correspondence configuration."
    )
    authoring: DiagramAuthoringContext = Field(description="Archived universal model and exact depiction bindings.")
    omitted_facets: tuple[OmittedDiagramFacet, ...] = Field(
        description="Explicit revision-scoped omissions with reasons."
    )


class ArchitecturePublicationContent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    inventory: ArchitectureInventory = Field(description="Accepted publication-wide coverage policy.")
    units: tuple[ArchitectureContractUnitContract, ...] = Field(min_length=1, description="Ordered accepted units.")

    def document(self) -> dict[str, JsonValue]:
        return TypeAdapter(dict[str, JsonValue]).validate_json(self.model_dump_json())


class ArchitectureContractCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    project_id: str = Field(description="Project owning the accepted architecture publication.")
    authority: str = Field(description="Authority of the accepted architecture contract.")
    revision: str = Field(description="Canonical content revision of the accepted publication.")
    inventory: ArchitectureInventory = Field(
        description="Accepted coverage policy shared by all units in the publication."
    )
    units: tuple[ArchitectureContractUnitContract, ...] = Field(
        min_length=1, description="Ordered immutable architecture contract units."
    )


class ArchitectureContractPublication(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(description="Immutable architecture publication identifier.")
    project_id: str = Field(description="Project owning the accepted architecture publication.")
    version: int = Field(description="Monotonically increasing project-local publication version.")
    authority: str = Field(description="Authority of the accepted architecture contract.")
    revision: str = Field(description="Canonical content revision of the accepted publication.")
    inventory: ArchitectureInventory = Field(
        description="Accepted coverage policy shared by all units in the publication."
    )
    units: tuple[ArchitectureContractUnitContract, ...] = Field(
        min_length=1, description="Ordered immutable architecture contract units."
    )
