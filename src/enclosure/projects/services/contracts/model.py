from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from ....shared.contracts.operating import OperatingContractBindingState, OperatingContractReferenceKind
from ....shared.contracts.variants import VariantTag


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

    state: OperatingContractBindingState = VariantTag(OperatingContractBindingState.CONFIGURED).defaulted(
        "Selects the ConfiguredOperatingContractBinding variant."
    )
    project_id: str
    contract: OperatingContract
    update_policy: OperatingContractUpdatePolicy
    bound_revision: int
    effective_revision: OperatingContractRevision


class UnconfiguredOperatingContractBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    state: OperatingContractBindingState = VariantTag(OperatingContractBindingState.UNCONFIGURED).defaulted(
        "Selects the UnconfiguredOperatingContractBinding variant."
    )
    project_id: str
