from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel

from .comparison import ArchitectureComparison


class HealthOutcome(StrEnum):
    HEALTHY = "healthy"
    ADVISORY = "advisory"
    GATING_FAILURE = "gating-failure"


class HealthFindingKind(StrEnum):
    """Select gating failures or advisory findings from a health report."""

    FAILURE = "failure"
    ADVISORY = "advisory"


class HealthEvidenceKind(StrEnum):
    SHAPE = "shape"
    FLOW = "flow"
    GUIDANCE = "guidance"


class HealthFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule: str = Field(description="Rule that produced the finding.")
    target: str = Field(description="Precise finding location used in report summaries.")
    message: str = Field(description="Actionable explanation of the finding.")
    next_action: str = Field(description="Deterministic remediation instruction.")


class ShapeHealthFinding(HealthFinding):
    kind: Literal[HealthEvidenceKind.SHAPE] = Field(description="Shape-evidence discriminator.")
    source_file: str = Field(description="Exact source file containing the violation.")
    realm: str = Field(description="Configured shape realm that selected the source file.")
    symbol_kind: str = Field(description="Kind of source symbol evaluated by the rule.")
    symbol_name: str = Field(description="Exact symbol name, empty only for a file-level finding.")
    actual: int | str | bool = Field(description="Observed rule value.")
    limit: int | str | bool = Field(description="Configured rule value.")


class FlowHealthFinding(HealthFinding):
    kind: Literal[HealthEvidenceKind.FLOW] = Field(description="Dependency-flow evidence discriminator.")
    violation_type: str = Field(description="Analyzer-defined flow violation type.")
    path: tuple[str, ...] = Field(description="Ordered dependency path containing the violation.")
    violation_index: int = Field(description="Index of the violating path destination or item.", ge=0)
    source_module: str = Field(description="Configured source-module identity when applicable.")
    target_module: str = Field(description="Configured target-module identity when applicable.")


class GuidanceHealthFinding(HealthFinding):
    kind: Literal[HealthEvidenceKind.GUIDANCE] = Field(description="Guidance-evidence discriminator.")
    related_ids: tuple[str, ...] = Field(description="Stable guidance identifiers related to the finding.")
    remediation: str = Field(description="Remediation category supplied by the owning guidance rule.")


class HealthFindingDocument(
    RootModel[Annotated[ShapeHealthFinding | FlowHealthFinding | GuidanceHealthFinding, Field(discriminator="kind")]]
):
    root: ShapeHealthFinding | FlowHealthFinding | GuidanceHealthFinding = Field(
        discriminator="kind", description="Typed architecture or guidance finding."
    )


class HealthReportSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(description="Stable health-report identifier.")
    title: str = Field(description="Human-readable health-report title.")
    failure_count: int = Field(description="Number of gating failures.", ge=0)
    advisory_count: int = Field(description="Number of advisory findings.", ge=0)


class HealthReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    revision: str = Field(description="SHA-256 revision of the complete canonical health report.")
    outcome: HealthOutcome = Field(description="Overall health outcome.")
    healthy: bool = Field(description="Whether all gating architecture and guidance rules pass.")
    reports: tuple[HealthReportSummary, ...] = Field(description="Compact architecture and guidance report summaries.")
    failure_count: int = Field(description="Total gating failures.", ge=0)
    advisory_count: int = Field(description="Total advisory findings.", ge=0)
    failure_kind: HealthFindingKind = Field(description="Typed selector for gating findings.")
    advisory_kind: HealthFindingKind = Field(description="Typed selector for advisory findings.")
    targets: tuple[str, ...] = Field(description="Distinct precise locations affected by findings.")
    next_actions: tuple[str, ...] = Field(description="Distinct deterministic remediation instructions.")
    failures: tuple[HealthFindingDocument, ...] = Field(description="Typed gating findings.")
    advisories: tuple[HealthFindingDocument, ...] = Field(description="Typed advisory findings.")


class ProjectHealthReport(HealthReport):
    comparison: ArchitectureComparison = Field(description="Typed structural comparison for this completed health run.")


class HealthFindingPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    revision: str = Field(description="SHA-256 revision of the complete canonical health report.")
    kind: HealthFindingKind = Field(description="Finding collection read by this page.")
    offset: int = Field(description="Finding offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum findings selected for this page.", ge=1)
    total: int = Field(description="Total findings in the selected collection.", ge=0)
    items: tuple[HealthFindingDocument, ...] = Field(description="Typed health findings in this bounded page.")
    has_more: bool = Field(description="Whether another health-finding page remains.")
    next_offset: int = Field(description="Finding offset for the next read.", ge=0)
