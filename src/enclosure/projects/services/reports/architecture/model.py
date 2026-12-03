from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from ...architecture_manifests.comparison.model import ArchitectureFindingDocument


class ArchitectureHealthGateDecision(StrEnum):
    CONFORMS_PASS = "conforms-pass"
    DOES_NOT_CONFORM_FAIL = "does-not-conform-fail"
    UNVERIFIED_FAIL = "unverified-fail"


class ArchitectureFindingPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    revision: str = Field(description="Exact health report revision to which this page belongs.")
    offset: int = Field(description="Zero-based finding offset at which this page begins.")
    limit: int = Field(description="Maximum number of findings selected for this bounded page.")
    total: int = Field(description="Total structural findings in this health report revision.")
    items: tuple[ArchitectureFindingDocument, ...] = Field(
        description="Typed structural findings selected for this page."
    )
    has_more: bool = Field(description="Whether another page remains after the selected findings.")
    next_offset: int = Field(description="Offset immediately after this page, used to request the next page.")
