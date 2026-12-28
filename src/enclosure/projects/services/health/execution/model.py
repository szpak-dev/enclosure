from abc import ABC
from enum import StrEnum

from modwire.application import CacheOutcome
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from .....shared.contracts.comparison import ArchitectureComparison
from .....shared.contracts.evidence import SourceEvidenceRecord
from .....shared.contracts.health_storage import HealthSourceRevision
from .....shared.contracts.manifest import ArchitectureContractManifest
from .....shared.contracts.variants import VariantTag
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
    kind: HealthWorkerMessageKind = VariantTag(HealthWorkerMessageKind.PHASE_STARTED).defaulted(
        "Selects the HealthPhaseToken variant."
    )
    phase: HealthExecutionPhase
    started_ns: int


class HealthPhaseDiagnostic(HealthExecutionValue):
    kind: HealthWorkerMessageKind = VariantTag(HealthWorkerMessageKind.PHASE_DIAGNOSTIC).defaulted(
        "Selects the HealthPhaseDiagnostic variant."
    )
    phase: HealthExecutionPhase
    duration_ns: int
    outcome: str
    item_count: int = 0


class HealthWorkerReady(HealthExecutionValue):
    kind: HealthWorkerMessageKind = VariantTag(HealthWorkerMessageKind.WORKER_READY).defaulted(
        "Selects the HealthWorkerReady variant."
    )


class HealthCacheOutcomeDiagnostic(HealthExecutionValue):
    kind: HealthWorkerMessageKind = VariantTag(HealthWorkerMessageKind.CACHE_OUTCOMES).defaulted(
        "Selects the HealthCacheOutcomeDiagnostic variant."
    )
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
    outcome: HealthRunOutcome = VariantTag(HealthRunOutcome.COMPLETED).defaulted(
        "Selects the CompletedHealthExecutionResult variant."
    )
    healthy: bool
    reports: tuple[dict[str, JsonValue], ...]
    comparison: ArchitectureComparison
    evidence: tuple[SourceEvidenceRecord, ...]
    source_revision: HealthSourceRevision


class IncompleteHealthExecutionResult(HealthExecutionResult):
    outcome: HealthRunOutcome = VariantTag(HealthRunOutcome.CANCELED).required(
        "Selects the IncompleteHealthExecutionResult variant.",
        HealthRunOutcome.TIMED_OUT,
        HealthRunOutcome.REJECTED,
        HealthRunOutcome.FAILED,
    )


class HealthExecutionResponse(HealthExecutionValue):
    kind: HealthWorkerMessageKind = VariantTag(HealthWorkerMessageKind.RESULT).defaulted(
        "Selects the HealthExecutionResponse variant."
    )
    result: CompletedHealthExecutionResult | IncompleteHealthExecutionResult = Field(discriminator="outcome")


class HealthWorkerMessage(HealthExecutionValue):
    message: HealthPhaseToken | HealthPhaseDiagnostic | HealthCacheOutcomeDiagnostic | HealthExecutionResponse = Field(
        discriminator="kind"
    )
