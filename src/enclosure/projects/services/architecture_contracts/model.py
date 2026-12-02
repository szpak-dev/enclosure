from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class ArchitectureContractDiagramKind(StrEnum):
    TREE_VIEW = "treeView-beta"
    CLASS_DIAGRAM = "classDiagram"


class ArchitectureClassPlacementInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    class_diagram_id: str
    class_element_id: str
    tree_diagram_id: str
    file_element_id: str


class ArchitectureClassPlacement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    class_diagram_id: str
    class_element_id: str
    tree_diagram_id: str
    file_element_id: str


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

    path: str
    reason: str


class ArchitectureContractUnitInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str
    diagram_set_id: str
    source_root: str
    coverage: ArchitectureContractCoverage
    diagrams: tuple[ArchitectureContractDiagramInput, ...] = Field(min_length=1)
    placements: tuple[ArchitectureClassPlacementInput, ...]
    exclusions: tuple[ArchitectureContractExclusionInput, ...]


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

    path: str
    reason: str


class ArchitectureContractUnitContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str
    diagram_set_id: str
    source_root: str
    coverage: ArchitectureContractCoverage
    diagrams: tuple[ArchitectureContractDiagramContract, ...] = Field(min_length=1)
    placements: tuple[ArchitectureClassPlacement, ...]
    exclusions: tuple[ArchitectureContractExclusionContract, ...]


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
