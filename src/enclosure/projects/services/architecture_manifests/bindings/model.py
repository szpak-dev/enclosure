from pydantic import BaseModel, ConfigDict, Field

from .....shared.contracts.assertions import ArchitectureAssertionReference
from .....shared.contracts.comparison import ArchitectureFindingDocument
from .....shared.contracts.evidence import EstablishedFact, FilesystemEntry, StructuralCoordinate
from .....shared.contracts.universal import ModelIdentity


class ArchitectureFileBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent file assertion bound to the observed file."
    )
    coordinate: StructuralCoordinate = Field(description="Exact governed path and observation scope for this file.")
    observed_file: FilesystemEntry = Field(description="File evidence supplied by the source inventory.")


class ArchitectureClassBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent class view bound to the source occurrence."
    )
    identity: ModelIdentity = Field(description="Universal nominal identity assigned to this view.")
    coordinate: StructuralCoordinate = Field(description="Exact source path and lexical owners of the bound class.")
    facts: tuple[EstablishedFact, ...] = Field(
        description="Established declaration-name facts for the bound occurrence."
    )


class ArchitectureBindingResolution(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    files: tuple[ArchitectureFileBinding, ...] = Field(description="Positively observed file bindings.")
    classes: tuple[ArchitectureClassBinding, ...] = Field(
        description="Unambiguous source declaration bindings, retaining separate views."
    )
    findings: tuple[ArchitectureFindingDocument, ...] = Field(description="Evidence preventing exact binding.")
