from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel

from .....diagrams.contracts.structure.model import ModelIdentity
from .....diagrams.contracts.structure.path import RelativeSourcePath
from .....diagrams.contracts.structure.requirements import OperationContract, TypeRequirement
from ...architecture_contracts.model import ArchitectureContractCoverage


class ArchitectureAssertionKind(StrEnum):
    FILE = "file"
    CLASS = "class"
    PROPERTY = "property"
    METHOD = "method"
    COVERAGE = "coverage"


class FileAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[ArchitectureAssertionKind.FILE] = Field(
        default=ArchitectureAssertionKind.FILE,
        description="Reference to one declared file.",
    )
    unit_key: str = Field(description="Contract unit containing the file assertion.")
    diagram_id: str = Field(description="TreeView containing the file element.")
    element_id: str = Field(description="File element within that TreeView.")


class ClassAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[ArchitectureAssertionKind.CLASS] = Field(
        default=ArchitectureAssertionKind.CLASS,
        description="Reference to one independent class depiction.",
    )
    unit_key: str = Field(description="Contract unit containing the class assertion.")
    diagram_id: str = Field(description="ClassDiagram containing this class depiction.")
    element_id: str = Field(description="Class element within that ClassDiagram.")


class PropertyAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[ArchitectureAssertionKind.PROPERTY] = Field(
        default=ArchitectureAssertionKind.PROPERTY,
        description="Reference to a declared property.",
    )
    owner: ClassAssertionReference = Field(description="Class depiction declaring the property.")
    name: str = Field(description="Exact property name within that depiction.")


class MethodAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[ArchitectureAssertionKind.METHOD] = Field(
        default=ArchitectureAssertionKind.METHOD,
        description="Reference to a revision-scoped operation.",
    )
    owner: ClassAssertionReference = Field(description="Class depiction declaring the operation.")
    position: int = Field(ge=0, description="Zero-based operation position within the accepted depiction.")


class CoverageAssertionReference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")
    kind: Literal[ArchitectureAssertionKind.COVERAGE] = Field(
        default=ArchitectureAssertionKind.COVERAGE,
        description="Reference to a contract unit's coverage requirement.",
    )
    unit_key: str = Field(description="Contract unit governed by the coverage requirement.")


class ArchitectureAssertionReference(
    RootModel[
        Annotated[
            FileAssertionReference
            | ClassAssertionReference
            | PropertyAssertionReference
            | MethodAssertionReference
            | CoverageAssertionReference,
            Field(discriminator="kind"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class ArchitectureAssertion(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")
    kind: ArchitectureAssertionKind = Field(description="Structural requirement represented by this assertion.")


class FileAssertion(ArchitectureAssertion, frozen=True):
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.FILE] = Field(
        default=ArchitectureAssertionKind.FILE,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    element_id: str = Field(description="Stable element identifier inside the accepted diagram.")
    path: RelativeSourcePath = Field(description="Normalized relative path of the declared file or coverage exclusion.")

    def reference(self) -> ArchitectureAssertionReference:
        return ArchitectureAssertionReference(
            FileAssertionReference(
                unit_key=self.unit_key,
                diagram_id=self.diagram_id,
                element_id=self.element_id,
            )
        )


class ClassAssertion(ArchitectureAssertion, frozen=True):
    identity: ModelIdentity = Field(description="Universal nominal identity assigned to this independent class view.")
    unit_key: str = Field(description="Contract unit that owns this assertion.")
    kind: Literal[ArchitectureAssertionKind.CLASS] = Field(
        default=ArchitectureAssertionKind.CLASS,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    element_id: str = Field(description="Stable element identifier inside the accepted diagram.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")

    def reference(self) -> ArchitectureAssertionReference:
        return ArchitectureAssertionReference(
            ClassAssertionReference(
                unit_key=self.unit_key,
                diagram_id=self.diagram_id,
                element_id=self.element_id,
            )
        )


class PropertyAssertion(ArchitectureAssertion, frozen=True):
    kind: Literal[ArchitectureAssertionKind.PROPERTY] = Field(
        default=ArchitectureAssertionKind.PROPERTY,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    owner: ClassAssertionReference = Field(description="Exact class assertion that owns this property.")
    name: str = Field(description="Exact declared name; aliases and spelling variants are not normalized.")
    type: TypeRequirement = Field(description="Accepted named type and its ordered generic arguments.")

    def reference(self) -> ArchitectureAssertionReference:
        return ArchitectureAssertionReference(PropertyAssertionReference(owner=self.owner, name=self.name))


class MethodAssertion(ArchitectureAssertion, frozen=True):
    kind: Literal[ArchitectureAssertionKind.METHOD] = Field(
        default=ArchitectureAssertionKind.METHOD,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    owner: ClassAssertionReference = Field(description="Exact class assertion that owns this operation.")
    operation: OperationContract = Field(
        description="Revision-scoped operation with ordered parameters and result requirements."
    )

    def reference(self) -> ArchitectureAssertionReference:
        return ArchitectureAssertionReference(
            MethodAssertionReference(
                owner=self.owner,
                position=self.operation.position,
            )
        )


class CoverageAssertion(ArchitectureAssertion, frozen=True):
    unit_key: str = Field(description="Contract unit governed by this coverage requirement.")
    kind: Literal[ArchitectureAssertionKind.COVERAGE] = Field(
        default=ArchitectureAssertionKind.COVERAGE, description="Explicit coverage requirement."
    )
    coverage: ArchitectureContractCoverage = Field(description="Declared-only or closed source inventory coverage.")
    root: RelativeSourcePath = Field(description="Exact source root governed by this coverage assertion.")

    def reference(self) -> ArchitectureAssertionReference:
        return ArchitectureAssertionReference(CoverageAssertionReference(unit_key=self.unit_key))


class ArchitectureAssertionDocument(
    RootModel[
        Annotated[
            FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion | CoverageAssertion,
            Field(discriminator="kind"),
        ]
    ]
):
    root: FileAssertion | ClassAssertion | PropertyAssertion | MethodAssertion | CoverageAssertion = Field(
        discriminator="kind"
    )
