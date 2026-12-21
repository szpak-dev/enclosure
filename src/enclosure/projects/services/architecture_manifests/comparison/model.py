from dataclasses import dataclass

from modwire.application import DeclarationFamily

from .....shared.contracts.comparison import ArchitectureInventoryCounts, StructuralEvaluation
from .....shared.contracts.evidence import EstablishedFact, InventoryEvidence, ProjectionResult, UnresolvedFact
from .....shared.contracts.path import RelativeSourcePath
from ..bindings.model import ArchitectureBindingResolution


@dataclass(frozen=True)
class CoverageDeclarationIdentity:
    language: str
    path: RelativeSourcePath
    family: DeclarationFamily
    qualified_name: str
    ordinal: int
    content_digest: str


@dataclass(frozen=True)
class ArchitectureUnitEvaluation:
    bindings: ArchitectureBindingResolution
    projection: ProjectionResult
    result: StructuralEvaluation


@dataclass(frozen=True)
class ArchitectureInventoryIndex:
    observed_files: frozenset[RelativeSourcePath]
    declared_files: frozenset[RelativeSourcePath]
    bound_declarations: frozenset[CoverageDeclarationIdentity]
    uncertain_declarations: frozenset[CoverageDeclarationIdentity]
    observed_declarations: dict[CoverageDeclarationIdentity, tuple[EstablishedFact, ...]]
    inventories_by_file: dict[RelativeSourcePath, tuple[InventoryEvidence, ...]]
    unresolved_by_file: dict[RelativeSourcePath, tuple[UnresolvedFact, ...]]


@dataclass(frozen=True)
class ArchitectureCoverageEvaluation:
    counts: ArchitectureInventoryCounts
    result: StructuralEvaluation
