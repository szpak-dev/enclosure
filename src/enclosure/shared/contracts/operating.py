from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class OperatingContractReferenceKind(StrEnum):
    GUIDANCE = "guidance"
    POLICY = "policy"
    ARCHITECTURE = "architecture"


class OperatingContractBindingState(StrEnum):
    CONFIGURED = "configured"
    UNCONFIGURED = "unconfigured"


class OperatingContractUpdatePolicy(StrEnum):
    PINNED = "pinned"
    FOLLOW_LATEST = "follow-latest"


class OperatingContractReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: OperatingContractReferenceKind = Field(description="Referenced contract kind.")
    id: str = Field(description="Identifier owned by the referenced domain.", min_length=1)
    authority: str = Field(description="Canonical authority of the referenced contract.", min_length=1)
    revision: str = Field(description="Immutable referenced revision.", min_length=1)
