from enum import IntEnum, StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .correspondence import ProfileRevision


class ConformanceEngineRevision(StrEnum):
    UNIVERSAL_V4 = "universal-structural-v4"
    UNIVERSAL_V5 = "universal-structural-v5"
    UNIVERSAL_V6 = "universal-structural-v6"
    UNIVERSAL_V7 = "universal-structural-v7"


class ConformanceRuntimeRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    engine_revision: ConformanceEngineRevision = Field(description="Exact structural evaluator semantics.")
    profiles: tuple[ProfileRevision, ...] = Field(
        description="Deterministically ordered exact correspondence profiles available in this runtime."
    )


class SourceCaptureRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope_key: str = Field(description="Scope key carried by SourceCaptureRevision.")
    profile: ProfileRevision = Field(description="Profile carried by SourceCaptureRevision.")
    source_digest: str = Field(description="Source digest carried by SourceCaptureRevision.")
    producer_revision: str = Field(description="Producer revision carried by SourceCaptureRevision.")
    capabilities_digest: str = Field(description="Capabilities digest carried by SourceCaptureRevision.")
    scope_digest: str = Field(description="Scope digest carried by SourceCaptureRevision.")
    digest: str = Field(description="Digest carried by SourceCaptureRevision.")


class ConformanceInputRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    manifest_digest: str = Field(description="Manifest digest carried by ConformanceInputRevision.")
    model_revision: str = Field(description="Model revision carried by ConformanceInputRevision.")
    configuration_digest: str = Field(description="Configuration digest carried by ConformanceInputRevision.")
    filesystem_digest: str = Field(description="Filesystem digest carried by ConformanceInputRevision.")
    captures: tuple[SourceCaptureRevision, ...] = Field(description="Captures carried by ConformanceInputRevision.")
    runtime: ConformanceRuntimeRevision = Field(description="Evaluator and available catalogue used by this run.")
    digest: str = Field(description="Digest carried by ConformanceInputRevision.")


class StructuralDocumentVersion(IntEnum):
    UNIVERSAL_V1 = 8
    UNIVERSAL_V2 = 9


class DigestAlgorithm(StrEnum):
    SHA256 = "sha256"
