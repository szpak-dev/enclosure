from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .comparison import ArchitectureFindingDocument, AssertionReceipt, OmittedAssertion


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


class ArchitectureReceiptPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: str = Field(description="Exact health report revision to which this page belongs.")
    offset: int = Field(description="Zero-based receipt offset.")
    limit: int = Field(description="Maximum number of receipts in this page.")
    total: int = Field(description="Total receipts in the comparison.")
    items: tuple[AssertionReceipt, ...] = Field(description="Evidence-backed results for asserted coordinates.")
    has_more: bool = Field(description="Whether additional receipts remain.")
    next_offset: int = Field(description="Offset immediately after this page.")


class ArchitectureOmissionPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: str = Field(description="Exact health report revision to which this page belongs.")
    offset: int = Field(description="Zero-based omitted assertion offset.")
    limit: int = Field(description="Maximum number of omitted assertions in this page.")
    total: int = Field(description="Total omitted assertion coordinates, retaining independent views.")
    items: tuple[OmittedAssertion, ...] = Field(description="Omitted facets with original coordinates and reasons.")
    has_more: bool = Field(description="Whether additional omitted assertions remain.")
    next_offset: int = Field(description="Offset immediately after this page.")
