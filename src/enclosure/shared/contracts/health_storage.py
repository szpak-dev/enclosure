from enum import IntEnum, StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .correspondence import LanguageScope
from .evidence import FileObservationRevision


class HealthArtifactCollection(StrEnum):
    FINDINGS = "findings"
    RECEIPTS = "receipts"
    EVIDENCE = "evidence"
    FAILURES = "failures"
    ADVISORIES = "advisories"
    OMISSIONS = "omissions"


class HealthArtifactLimit(IntEnum):
    RETENTION_SECONDS = 3600
    PAGE_DEFAULT = 50
    PAGE_MAXIMUM = 200


class HealthArtifactBudgetKey(IntEnum):
    GLOBAL = 1


class HealthProducerPackage(StrEnum):
    MODWIRE = "modwire"


class HealthScopeRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: LanguageScope = Field(description="Exact accepted language scope and its scan policy.")
    source_digest: str = Field(description="Modwire inventory digest captured for this scope.")


class HealthSourceRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    report_digest: str = Field(description="Modwire inventory digest used by the architecture reports.")
    scopes: tuple[HealthScopeRevision, ...] = Field(description="Inventory pins for every conformance scope.")
    filesystems: tuple[FileObservationRevision, ...] = Field(
        description="Exact file observation pins captured by the worker."
    )
