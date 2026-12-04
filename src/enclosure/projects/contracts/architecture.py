from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from ...diagrams.contracts import DiagramAuthoringContext, OmittedDiagramFacet, RelativeSourcePath
from ..errors import ProjectsError
from .configuration import CorrespondenceConfiguration


class ArchitectureContractDiagramKind(StrEnum):
    TREE_VIEW = "treeView-beta"
    CLASS_DIAGRAM = "classDiagram"


class ArchitectureClassPlacementInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    class_diagram_id: str = Field(description="Accepted ClassDiagram containing the placed class.")
    class_element_id: str = Field(description="Exact class element identifier within the accepted ClassDiagram.")
    tree_diagram_id: str = Field(description="Accepted TreeView containing the destination file.")
    file_element_id: str = Field(description="Exact file element identifier within the accepted TreeView.")
    scope_key: str = Field(min_length=1, description="Published language scope owning this source declaration.")
    source_owner: tuple[Annotated[str, Field(pattern=r"^\S(?:[\s\S]*\S)?$")], ...] = Field(
        description="Exact lexical owner chain enclosing the source class."
    )


class ArchitectureClassPlacement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    class_diagram_id: str = Field(description="Accepted ClassDiagram containing the placed class.")
    class_element_id: str = Field(description="Exact class element identifier within the accepted ClassDiagram.")
    tree_diagram_id: str = Field(description="Accepted TreeView containing the destination file.")
    file_element_id: str = Field(description="Exact file element identifier within the accepted TreeView.")
    scope_key: str = Field(min_length=1, description="Published language scope owning this source declaration.")
    source_owner: tuple[Annotated[str, Field(pattern=r"^\S(?:[\s\S]*\S)?$")], ...] = Field(
        description="Exact lexical owner chain enclosing the source class."
    )


class ArchitectureContractCoverage(StrEnum):
    CLOSED = "closed"
    DECLARED = "declared"


class ArchitectureContractDiagramInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    diagram_id: str = Field(description="Identifier of the accepted structural diagram.")
    expected_revision: int = Field(description="Exact diagram revision accepted for publication.")
    kind: ArchitectureContractDiagramKind = Field(description="Structural diagram kind.")


class ArchitectureContractExclusionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: RelativeSourcePath = Field(description="Unit-relative file or subtree excluded from coverage.")
    reason: str = Field(pattern=r"^\S(?:[\s\S]*\S)?$", description="Reason for excluding this path from coverage.")

    @model_validator(mode="after")
    def validate_exclusion(self) -> Self:
        if self.path.is_root():
            raise ProjectsError("A coverage exclusion cannot exclude the entire unit root.")
        return self


class ArchitectureContractUnitInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(pattern=r"^\S(?:[\s\S]*\S)?$", description="Unique normalized contract unit key.")
    diagram_set_id: str = Field(pattern=r"^\S(?:[\s\S]*\S)?$", description="Diagram set governed by this unit.")
    source_root: RelativeSourcePath = Field(description="Normalized workspace-relative root governed by the unit.")
    coverage: ArchitectureContractCoverage = Field(description="Declared-only or closed inventory coverage.")
    diagrams: tuple[ArchitectureContractDiagramInput, ...] = Field(
        min_length=1, description="Exact diagram revisions comprising this unit."
    )
    placements: tuple[ArchitectureClassPlacementInput, ...] = Field(
        description="Explicit class-view to file and source-scope bindings."
    )
    exclusions: tuple[ArchitectureContractExclusionInput, ...] = Field(
        description="Accepted unit-relative coverage exclusions and their reasons."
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
    kind: ArchitectureContractDiagramKind = Field(description="Structural diagram kind.")
    snapshot_version: int = Field(description="Producer snapshot schema version.")
    registry_fingerprint: str = Field(description="Producer registry fingerprint for the archived snapshot.")
    snapshot_digest: str = Field(description="Canonical digest of the archived diagram snapshot.")
    snapshot: dict[str, JsonValue] = Field(description="Immutable canonical diagram snapshot.")


class ArchitectureContractExclusionContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: RelativeSourcePath = Field(description="Normalized relative path of the declared file or coverage exclusion.")
    reason: str = Field(description="Explicit rationale for excluding the relative path from coverage.")


class ArchitectureContractUnitContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(description="Stable contract-unit identifier within this publication.")
    diagram_set_id: str = Field(description="Diagram set containing the accepted views.")
    source_root: RelativeSourcePath = Field(description="Normalized workspace-relative root governed by the unit.")
    coverage: ArchitectureContractCoverage = Field(description="Declared-only or closed inventory coverage.")
    diagrams: tuple[ArchitectureContractDiagramContract, ...] = Field(
        min_length=1, description="Exact diagram revisions comprising this unit."
    )
    placements: tuple[ArchitectureClassPlacement, ...] = Field(
        description="Explicit class-view to file and source-scope bindings."
    )
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Accepted unit-relative coverage exclusions and their reasons."
    )
    correspondence: CorrespondenceConfiguration = Field(
        description="Pinned language scopes and correspondence configuration."
    )
    authoring: DiagramAuthoringContext = Field(description="Archived universal model and exact depiction bindings.")
    omitted_facets: tuple[OmittedDiagramFacet, ...] = Field(
        description="Explicit revision-scoped omissions with reasons."
    )


class ArchitectureContractCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    project_id: str = Field(description="Project owning the accepted architecture publication.")
    authority: str = Field(description="Authority of the accepted architecture contract.")
    revision: str = Field(description="Canonical content revision of the accepted publication.")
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
    units: tuple[ArchitectureContractUnitContract, ...] = Field(
        min_length=1, description="Ordered immutable architecture contract units."
    )
