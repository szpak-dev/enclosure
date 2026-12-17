from pydantic import BaseModel, Field

from .assertions import ArchitectureAssertionDocument, ArchitectureAssertionReference
from .comparison import ArchitectureFindingKind, ArchitectureStructuralDifference, OmittedAssertion
from .correspondence import UnverifiedReason
from .evidence import StructuralCoordinate
from .universal import ModelIdentity


class ExplorerTypeName(BaseModel):
    identity: ModelIdentity = Field(description="Registered universal identity used by the expected signature.")
    name: str = Field(description="Accepted UML display name for the type.")


class ExplorerAssertion(BaseModel):
    assertion: ArchitectureAssertionDocument = Field(description="One requirement from an accepted diagram view.")
    coordinate: StructuralCoordinate = Field(description="File and symbol placement resolved by the manifest.")
    language: str | None = Field(description="Pinned language for a symbol, absent for filesystem assertions.")


class ProjectConformanceOutline(BaseModel):
    manifest_digest: str | None = Field(description="Accepted manifest digest, absent for an unconfigured project.")
    assertions: tuple[ExplorerAssertion, ...] = Field(description="Declared files and mapped symbols in diagram order.")
    types: tuple[ExplorerTypeName, ...] = Field(description="Display names from the model pinned by this publication.")


class ExplorerFinding(BaseModel):
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent view that produced this finding."
    )
    kind: ArchitectureFindingKind = Field(description="Verdict reported for this finding.")
    coordinate: StructuralCoordinate = Field(description="Location and facet involved in the finding.")
    reason: UnverifiedReason | None = Field(description="Reported reason when a facet could not be verified.")
    detail: str | None = Field(description="Concrete explanation provided by the evaluator.")
    differences: tuple[ArchitectureStructuralDifference, ...] = Field(description="Expected and observed facts.")


class WorkspaceConformanceResult(BaseModel):
    manifest_digest: str = Field(description="Exact accepted manifest evaluated by this workspace check.")
    notices: tuple[ExplorerFinding, ...] = Field(description="Every structural finding in this completed check.")
    omissions: tuple[OmittedAssertion, ...] = Field(description="Every explicitly omitted facet and its reason.")
    verified: tuple[ArchitectureAssertionReference, ...] = Field(description="Assertions with positive receipts.")
