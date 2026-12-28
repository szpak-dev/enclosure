from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from ..health.model import GuidanceRequirement
from ..routing.model import GuidanceReason


class WorkspaceReadiness(StrEnum):
    READY = "ready"
    INCOMPLETE = "incomplete"
    CONFLICTED = "conflicted"


class WorkspaceAuthorityKind(StrEnum):
    PROJECT_OPERATING_CONTRACT = "project-operating-contract"


class ContextCoverageStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"


class ContextOmissionCode(StrEnum):
    OPTIONAL_BUDGET_EXHAUSTED = "optional-budget-exhausted"


class ContextStopCondition(StrEnum):
    SELECTED_GUIDANCE_AND_CHECKS = "selected-guidance-and-checks"
    RESOLVE_CONTEXT_GAPS = "resolve-context-gaps"


class WorkspaceAuthority(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: WorkspaceAuthorityKind
    id: str
    revision: str
    provenance: str


class WorkspaceContextDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str
    message: str
    guidance_ids: tuple[str, ...]


class ReceiptItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    record_id: str
    title: str
    requirement: GuidanceRequirement
    reason: GuidanceReason
    explanation: str
    authority: str
    revision: str
    checks: tuple[str, ...]


class ContextBudget(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    used_optional_characters: int
    optional_character_limit: int


class ContextCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: ContextCoverageStatus
    selected_count: int
    omitted_count: int
    diagnostic_count: int


class ContextOmission(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: ContextOmissionCode
    guidance_ids: tuple[str, ...]
    message: str


class ContextReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    authority: WorkspaceAuthority
    items: tuple[ReceiptItem, ...]
    required_checks: tuple[str, ...]
    budget: ContextBudget
    coverage: ContextCoverage
    omissions: tuple[ContextOmission, ...]
    diagnostics: tuple[WorkspaceContextDiagnostic, ...]
    stop_condition: ContextStopCondition
