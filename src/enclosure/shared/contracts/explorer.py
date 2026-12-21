from datetime import datetime

from pydantic import BaseModel, Field

from .architecture import (
    ArchitectureContractCoverage,
    ArchitectureContractExclusionContract,
    ArchitectureDirectoryExclusion,
    ArchitectureInventoryAsset,
)
from .assertions import ArchitectureAssertionDocument, ArchitectureAssertionReference
from .comparison import ArchitectureFindingKind, ArchitectureStructuralDifference, OmittedAssertion
from .correspondence import UnverifiedReason
from .evidence import StructuralCoordinate
from .path import RelativeSourcePath
from .universal import ModelIdentity, StructuralDiagramKind


class ExplorerTypeName(BaseModel):
    identity: ModelIdentity = Field(description="Registered universal identity used by the expected signature.")
    name: str = Field(description="Accepted UML display name for the type.")


class ExplorerAssertion(BaseModel):
    assertion: ArchitectureAssertionDocument = Field(description="One requirement from an accepted diagram view.")
    coordinate: StructuralCoordinate = Field(description="File and symbol placement resolved by the manifest.")
    language: str | None = Field(description="Pinned language for a symbol, absent for filesystem assertions.")


class AcceptedDiagramView(BaseModel):
    diagram_id: str = Field(description="Diagram represented by this archived snapshot.")
    diagram_revision: int = Field(description="Revision pinned by the selected publication.")
    diagram_kind: StructuralDiagramKind = Field(description="Structural notation used by this diagram.")
    source: str = Field(description="Mermaid source rendered from the archived snapshot.")


class AcceptedCoverageView(BaseModel):
    excluded_directories: tuple[ArchitectureDirectoryExclusion, ...] = Field(
        description="Excluded directory names and reasons."
    )
    file_only: tuple[ArchitectureInventoryAsset, ...] = Field(
        description="File-only assets and reasons under this root."
    )
    source_root: RelativeSourcePath = Field(description="Workspace-relative root of the accepted inventory.")
    coverage: ArchitectureContractCoverage = Field(description="Inventory policy pinned by the publication.")
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Excluded paths and their reasons."
    )


class ProjectConformanceOutline(BaseModel):
    publication_id: str | None = Field(description="Immutable publication owning these expectations.")
    manifest_digest: str | None = Field(description="Accepted manifest digest, absent for an unconfigured project.")
    assertions: tuple[ExplorerAssertion, ...] = Field(description="Declared files and mapped symbols in diagram order.")
    types: tuple[ExplorerTypeName, ...] = Field(description="Display names from the model pinned by this publication.")


class ExplorerFinding(BaseModel):
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent view that produced this finding."
    )
    kind: ArchitectureFindingKind = Field(description="Verdict reported for this finding.")
    coordinate: StructuralCoordinate = Field(description="Location and facet involved in the finding.")
    reason: UnverifiedReason | None = Field(
        default=None, description="Reported reason when a facet could not be verified."
    )
    detail: str | None = Field(default=None, description="Concrete explanation provided by the evaluator.")
    differences: tuple[ArchitectureStructuralDifference, ...] = Field(
        default=(), description="Expected and observed facts."
    )


class WorkspaceConformanceResult(BaseModel):
    checked_at: datetime = Field(description="Server time of the last successful check of this result.")
    revision: str = Field(description="Exact health report revision for freshness-checked evidence reads.")
    manifest_digest: str = Field(description="Exact accepted manifest evaluated by this workspace check.")
    notices: tuple[ExplorerFinding, ...] = Field(description="Every structural finding in this completed check.")
    omissions: tuple[OmittedAssertion, ...] = Field(description="Every explicitly omitted facet and its reason.")
    verified: tuple[ArchitectureAssertionReference, ...] = Field(description="Assertions with positive receipts.")


class LatestWorkspaceCheck(BaseModel):
    completed: WorkspaceConformanceResult | None = Field(description="Latest retained workspace check, when available.")
