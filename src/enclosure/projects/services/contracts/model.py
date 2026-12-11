from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ....shared.contracts.operating import OperatingContractBindingState, OperatingContractReferenceKind


class OperatingContractUpdatePolicy(StrEnum):
    PINNED = "pinned"
    FOLLOW_LATEST = "follow-latest"


class OperatingContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    authority: str
    provenance: str


class OperatingContractReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: OperatingContractReferenceKind
    id: str
    authority: str
    revision: str


class OperatingContractRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    contract_id: str
    version: int
    references: tuple[OperatingContractReference, ...]


class ConfiguredOperatingContractBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    state: Literal[OperatingContractBindingState.CONFIGURED] = OperatingContractBindingState.CONFIGURED
    project_id: str
    contract: OperatingContract
    update_policy: OperatingContractUpdatePolicy
    bound_revision: int
    effective_revision: OperatingContractRevision


class UnconfiguredOperatingContractBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    state: Literal[OperatingContractBindingState.UNCONFIGURED] = OperatingContractBindingState.UNCONFIGURED
    project_id: str
