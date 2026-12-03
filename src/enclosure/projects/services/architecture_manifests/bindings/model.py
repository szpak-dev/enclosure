from pydantic import BaseModel, ConfigDict, Field

from .....diagrams.contracts.structure.model import ModelIdentity
from ...architecture_conformance.evidence.model import EstablishedFact, FilesystemEntry, StructuralCoordinate
from ..assertions.model import ArchitectureAssertionReference
from ..comparison.model import ArchitectureFindingDocument


class ArchitectureFileBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent file assertion bound to the observed file."
    )
    observed_file: FilesystemEntry = Field(description="File evidence supplied by the source inventory.")


class ArchitectureClassBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent class view bound to the source occurrence."
    )
    identity: ModelIdentity = Field(description="Universal nominal identity assigned to this view.")
    coordinate: StructuralCoordinate = Field(description="Exact source path and lexical owners of the bound class.")
    facts: tuple[EstablishedFact, ...] = Field(description="Projected facts belonging to the bound source occurrence.")


class ArchitectureBindingResolution(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    files: tuple[ArchitectureFileBinding, ...] = Field(description="Positively observed file bindings.")
    classes: tuple[ArchitectureClassBinding, ...] = Field(
        description="Unambiguous source declaration bindings, retaining separate views."
    )
    findings: tuple[ArchitectureFindingDocument, ...] = Field(description="Evidence preventing exact binding.")
