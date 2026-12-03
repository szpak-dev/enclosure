from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from ....diagrams.contracts.structure.authoring import DiagramAuthoringContext
from ....diagrams.contracts.structure.path import RelativeSourcePath
from ....diagrams.contracts.structure.selection import OmittedDiagramFacet
from ...errors import ProjectsError
from ..architecture_conformance.correspondence.configuration import CorrespondenceConfiguration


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

    diagram_id: str
    expected_revision: int
    kind: ArchitectureContractDiagramKind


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
    source_root: RelativeSourcePath
    coverage: ArchitectureContractCoverage
    diagrams: tuple[ArchitectureContractDiagramInput, ...] = Field(min_length=1)
    placements: tuple[ArchitectureClassPlacementInput, ...]
    exclusions: tuple[ArchitectureContractExclusionInput, ...]
    correspondence: CorrespondenceConfiguration = Field(
        description="Pinned language scopes and correspondence configuration."
    )
    authoring: DiagramAuthoringContext = Field(description="Exact universal model and depiction bindings to archive.")
    omitted_facets: tuple[OmittedDiagramFacet, ...] = Field(
        description="Explicit revision-scoped omissions with reasons."
    )


class ArchitectureContractDiagramContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    diagram_id: str
    diagram_revision: int
    kind: ArchitectureContractDiagramKind
    snapshot_version: int
    registry_fingerprint: str
    snapshot_digest: str
    snapshot: dict[str, JsonValue]


class ArchitectureContractExclusionContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: RelativeSourcePath = Field(description="Normalized relative path of the declared file or coverage exclusion.")
    reason: str = Field(description="Explicit rationale for excluding the relative path from coverage.")


class ArchitectureContractUnitContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str
    diagram_set_id: str
    source_root: RelativeSourcePath
    coverage: ArchitectureContractCoverage
    diagrams: tuple[ArchitectureContractDiagramContract, ...] = Field(min_length=1)
    placements: tuple[ArchitectureClassPlacement, ...]
    exclusions: tuple[ArchitectureContractExclusionContract, ...]
    correspondence: CorrespondenceConfiguration = Field(
        description="Pinned language scopes and correspondence configuration."
    )
    authoring: DiagramAuthoringContext = Field(description="Archived universal model and exact depiction bindings.")
    omitted_facets: tuple[OmittedDiagramFacet, ...] = Field(
        description="Explicit revision-scoped omissions with reasons."
    )


class ArchitectureContractCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    project_id: str
    authority: str
    revision: str
    units: tuple[ArchitectureContractUnitContract, ...] = Field(min_length=1)


class ArchitectureContractPublication(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    project_id: str
    version: int
    authority: str
    revision: str
    units: tuple[ArchitectureContractUnitContract, ...] = Field(min_length=1)
