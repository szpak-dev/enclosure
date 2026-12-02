from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel

from enclosure.diagrams.services.contracts.structure.model import ArchitectureTypeReference, ParameterContract


class ArchitectureAssertionKind(StrEnum):
    FILE = "file"
    CLASS = "class"
    PROPERTY = "property"
    METHOD = "method"


class ArchitectureAssertion(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")

    id: str
    unit_key: str
    kind: ArchitectureAssertionKind


class FileAssertion(ArchitectureAssertion, frozen=True):
    id: str
    unit_key: str
    kind: Literal[ArchitectureAssertionKind.FILE] = ArchitectureAssertionKind.FILE
    diagram_id: str
    element_id: str
    path: str


class ClassAssertion(ArchitectureAssertion, frozen=True):
    id: str
    unit_key: str
    kind: Literal[ArchitectureAssertionKind.CLASS] = ArchitectureAssertionKind.CLASS
    diagram_id: str
    element_id: str
    name: str


class PropertyAssertion(ArchitectureAssertion, frozen=True):
    id: str
    unit_key: str
    kind: Literal[ArchitectureAssertionKind.PROPERTY] = ArchitectureAssertionKind.PROPERTY
    owner_id: str
    name: str
    type: ArchitectureTypeReference


class MethodAssertion(ArchitectureAssertion, frozen=True):
    id: str
    unit_key: str
    kind: Literal[ArchitectureAssertionKind.METHOD] = ArchitectureAssertionKind.METHOD
    owner_id: str
    name: str
    parameters: tuple[ParameterContract, ...]
    return_type: ArchitectureTypeReference


class ArchitectureAssertionDocument(
    RootModel[
        Annotated[FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion, Field(discriminator="kind")]
    ]
):
    root: FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion = Field(discriminator="kind")
