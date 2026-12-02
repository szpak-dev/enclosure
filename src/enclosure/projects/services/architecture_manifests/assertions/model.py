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

    id: str = Field(description="Stable assertion identifier within the accepted architecture publication.")
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: ArchitectureAssertionKind = Field(
        description="Discriminator selecting the structural assertion, difference, or finding variant."
    )


class FileAssertion(ArchitectureAssertion, frozen=True):
    id: str = Field(description="Stable assertion identifier within the accepted architecture publication.")
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.FILE] = Field(
        default=ArchitectureAssertionKind.FILE,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    element_id: str = Field(description="Stable element identifier inside the accepted diagram.")
    path: str = Field(description="Normalized relative path of the declared file or coverage exclusion.")


class ClassAssertion(ArchitectureAssertion, frozen=True):
    id: str = Field(description="Stable assertion identifier within the accepted architecture publication.")
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.CLASS] = Field(
        default=ArchitectureAssertionKind.CLASS,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    element_id: str = Field(description="Stable element identifier inside the accepted diagram.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")


class PropertyAssertion(ArchitectureAssertion, frozen=True):
    id: str = Field(description="Stable assertion identifier within the accepted architecture publication.")
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.PROPERTY] = Field(
        default=ArchitectureAssertionKind.PROPERTY,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    owner_id: str = Field(description="Identifier of the class assertion that owns this member.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")
    type: ArchitectureTypeReference = Field(description="Accepted named type and its ordered generic arguments.")


class MethodAssertion(ArchitectureAssertion, frozen=True):
    id: str = Field(description="Stable assertion identifier within the accepted architecture publication.")
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.METHOD] = Field(
        default=ArchitectureAssertionKind.METHOD,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    owner_id: str = Field(description="Identifier of the class assertion that owns this member.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")
    parameters: tuple[ParameterContract, ...] = Field(description="Accepted method parameters in declaration order.")
    return_type: ArchitectureTypeReference = Field(
        description="Accepted named return type and its ordered generic arguments."
    )


class ArchitectureAssertionDocument(
    RootModel[
        Annotated[FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion, Field(discriminator="kind")]
    ]
):
    root: FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion = Field(discriminator="kind")
