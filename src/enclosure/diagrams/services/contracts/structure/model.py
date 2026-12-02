from pydantic import BaseModel, ConfigDict


class ArchitectureTypeReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    arguments: tuple["ArchitectureTypeReference", ...]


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

    position: int
    name: str
    type: ArchitectureTypeReference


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
