from pydantic import BaseModel, ConfigDict, Field


class ArchitectureTypeReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")
    arguments: tuple["ArchitectureTypeReference", ...] = Field(
        description="Ordered recursive generic arguments of the named type."
    )


class FileContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    element_id: str
    path: str


class PropertyContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    type: ArchitectureTypeReference


class ParameterContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    position: int = Field(description="Zero-based position in the declared parameter sequence.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")
    type: ArchitectureTypeReference = Field(description="Accepted named type and its ordered generic arguments.")


class MethodContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    parameters: tuple[ParameterContract, ...]
    return_type: ArchitectureTypeReference


class ClassContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    element_id: str
    name: str
    properties: tuple[PropertyContract, ...]
    methods: tuple[MethodContract, ...]


class TreeStructureContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    files: tuple[FileContract, ...]


class ClassStructureContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    classes: tuple[ClassContract, ...]
