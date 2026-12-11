from abc import ABC
from enum import StrEnum
from typing import Annotated, Literal

from modwire.application import CacheOutcome
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from .....shared.contracts.comparison import ArchitectureComparison
from .....shared.contracts.evidence import SourceEvidenceRecord
from .....shared.contracts.health_storage import HealthSourceRevision
from .....shared.contracts.manifest import ArchitectureContractManifest
from ...reports.model import ArchitectureSource


class HealthExecutionValue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class HealthRunOutcome(StrEnum):
    COMPLETED = "completed"
    CANCELED = "canceled"
    TIMED_OUT = "timed-out"
    REJECTED = "rejected"
    FAILED = "failed"


class HealthWorkerReadiness(StrEnum):
    READY = "ready"
    TIMED_OUT = "timed-out"
    FAILED = "failed"


class HealthWorkerMessageKind(StrEnum):
    PHASE_STARTED = "phase-started"
    PHASE_DIAGNOSTIC = "phase-diagnostic"
    WORKER_READY = "worker-ready"
    CACHE_OUTCOMES = "cache-outcomes"
    RESULT = "result"


class HealthExecutionPhase(StrEnum):
    WORKER_BOOTSTRAP = "worker-bootstrap"
    SOURCE_INVENTORY = "source-inventory"
    MODWIRE_CODE_MAP = "modwire-code-map"
    ARCHITECTURE_CONFORMANCE = "architecture-conformance"
    MODWIRE_REPORTS = "modwire-reports"


class HealthPhaseToken(HealthExecutionValue):
    kind: Literal[HealthWorkerMessageKind.PHASE_STARTED] = HealthWorkerMessageKind.PHASE_STARTED
    phase: HealthExecutionPhase
    started_ns: int


class HealthPhaseDiagnostic(HealthExecutionValue):
    kind: Literal[HealthWorkerMessageKind.PHASE_DIAGNOSTIC] = HealthWorkerMessageKind.PHASE_DIAGNOSTIC
    phase: HealthExecutionPhase
    duration_ns: int
    outcome: str
    item_count: int = 0


class HealthWorkerReady(HealthExecutionValue):
    kind: Literal[HealthWorkerMessageKind.WORKER_READY] = HealthWorkerMessageKind.WORKER_READY


class HealthCacheOutcomeDiagnostic(HealthExecutionValue):
    kind: Literal[HealthWorkerMessageKind.CACHE_OUTCOMES] = HealthWorkerMessageKind.CACHE_OUTCOMES
    outcomes: tuple[CacheOutcome, ...]


class HealthExecutionRequest(HealthExecutionValue):
    run_id: str
    source: ArchitectureSource
    manifest: ArchitectureContractManifest


class HealthExecutionResult(HealthExecutionValue, ABC):
    cache_outcomes: tuple[CacheOutcome, ...]
    phase_diagnostics: tuple[HealthPhaseDiagnostic, ...]
    detail: str


class CompletedHealthExecutionResult(HealthExecutionResult):
    outcome: Literal[HealthRunOutcome.COMPLETED] = HealthRunOutcome.COMPLETED
    healthy: bool
    reports: tuple[dict[str, JsonValue], ...]
    comparison: ArchitectureComparison
    evidence: tuple[SourceEvidenceRecord, ...]
    source_revision: HealthSourceRevision


class IncompleteHealthExecutionResult(HealthExecutionResult):
    outcome: Literal[
        HealthRunOutcome.CANCELED,
        HealthRunOutcome.TIMED_OUT,
        HealthRunOutcome.REJECTED,
        HealthRunOutcome.FAILED,
    ]


class HealthExecutionResponse(HealthExecutionValue):
    kind: Literal[HealthWorkerMessageKind.RESULT] = HealthWorkerMessageKind.RESULT
    result: Annotated[
        CompletedHealthExecutionResult | IncompleteHealthExecutionResult,
        Field(discriminator="outcome"),
    ]


class HealthWorkerMessage(HealthExecutionValue):
    message: Annotated[
        HealthPhaseToken | HealthPhaseDiagnostic | HealthCacheOutcomeDiagnostic | HealthExecutionResponse,
        Field(discriminator="kind"),
    ]
