from modwire.application import SourceDeclaration, SourceFile
from pydantic import BaseModel, ConfigDict

from ..comparison.model import ArchitectureFindingDocument


class ArchitectureFileBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    assertion_id: str
    observed_file: SourceFile


class ArchitectureClassBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    assertion_id: str
    observed_class: SourceDeclaration


class ArchitectureBindingResolution(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    files: tuple[ArchitectureFileBinding, ...]
    classes: tuple[ArchitectureClassBinding, ...]
    findings: tuple[ArchitectureFindingDocument, ...]
