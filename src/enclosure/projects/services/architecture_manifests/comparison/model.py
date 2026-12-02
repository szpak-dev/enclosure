from enum import StrEnum
from typing import Annotated, Literal

from modwire.application import (
    CapabilityCoverage,
    SourceParameter,
    SourceTypeAbsent,
    SourceTypeReference,
    SourceTypeUnsupported,
)
from pydantic import BaseModel, ConfigDict, Field, RootModel

from enclosure.diagrams.services.contracts.structure.model import ArchitectureTypeReference, ParameterContract


class ArchitectureDifferenceKind(StrEnum):
    TYPE = "type"
    PARAMETERS = "parameters"


class ArchitectureStructuralDifference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")

    kind: ArchitectureDifferenceKind
    coordinate: str


class ArchitectureTypeDifference(ArchitectureStructuralDifference, frozen=True):
    kind: Literal[ArchitectureDifferenceKind.TYPE] = ArchitectureDifferenceKind.TYPE
    expected: ArchitectureTypeReference
    observed: SourceTypeReference


class ArchitectureParameterDifference(ArchitectureStructuralDifference, frozen=True):
    kind: Literal[ArchitectureDifferenceKind.PARAMETERS] = ArchitectureDifferenceKind.PARAMETERS
    expected: tuple[ParameterContract, ...]
    observed: tuple[SourceParameter, ...]


class ArchitectureDifferenceDocument(
    RootModel[Annotated[ArchitectureTypeDifference | ArchitectureParameterDifference, Field(discriminator="kind")]]
):
    root: ArchitectureTypeDifference | ArchitectureParameterDifference = Field(discriminator="kind")


class ArchitectureFindingKind(StrEnum):
    MISSING = "missing"
    DUPLICATE = "duplicate"
    MISMATCHED = "mismatched"
    UNEXPECTED = "unexpected"
    UNVERIFIED = "unverified"
    MISSING_TYPE = "missing_type"
    UNSUPPORTED_TYPE = "unsupported_type"


class ArchitectureFinding(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")

    kind: ArchitectureFindingKind


class ArchitectureMissingFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.MISSING] = ArchitectureFindingKind.MISSING
    assertion_id: str
    coordinate: str


class ArchitectureDuplicateFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.DUPLICATE] = ArchitectureFindingKind.DUPLICATE
    assertion_id: str
    observed_ids: tuple[str, ...]


class ArchitectureMismatchFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.MISMATCHED] = ArchitectureFindingKind.MISMATCHED
    assertion_id: str
    differences: tuple[ArchitectureDifferenceDocument, ...]


class ArchitectureUnexpectedFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNEXPECTED] = ArchitectureFindingKind.UNEXPECTED
    observed_id: str
    coordinate: str


class ArchitectureUnverifiedFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNVERIFIED] = ArchitectureFindingKind.UNVERIFIED
    coordinate: str
    capabilities: tuple[CapabilityCoverage, ...]


class ArchitectureMissingTypeFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.MISSING_TYPE] = ArchitectureFindingKind.MISSING_TYPE
    assertion_id: str
    coordinate: str
    expected: ArchitectureTypeReference
    observed: SourceTypeAbsent


class ArchitectureUnsupportedTypeFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNSUPPORTED_TYPE] = ArchitectureFindingKind.UNSUPPORTED_TYPE
    assertion_id: str
    coordinate: str
    observed: SourceTypeUnsupported


class ArchitectureFindingDocument(
    RootModel[
        Annotated[
            ArchitectureMissingFinding
            | ArchitectureDuplicateFinding
            | ArchitectureMismatchFinding
            | ArchitectureUnexpectedFinding
            | ArchitectureUnverifiedFinding
            | ArchitectureMissingTypeFinding
            | ArchitectureUnsupportedTypeFinding,
            Field(discriminator="kind"),
        ]
    ]
):
    root: (
        ArchitectureMissingFinding
        | ArchitectureDuplicateFinding
        | ArchitectureMismatchFinding
        | ArchitectureUnexpectedFinding
        | ArchitectureUnverifiedFinding
        | ArchitectureMissingTypeFinding
        | ArchitectureUnsupportedTypeFinding
    ) = Field(discriminator="kind")


class ArchitectureComparisonConclusion(StrEnum):
    CONFORMS = "conforms"
    DOES_NOT_CONFORM = "does_not_conform"
    UNVERIFIED = "unverified"


class ArchitectureComparison(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")

    schema_version: int
    contract_digest: str
    source_digest: str
    conclusion: ArchitectureComparisonConclusion
    findings: tuple[ArchitectureFindingDocument, ...]
    digest_algorithm: str
    digest: str
    failed_count: int
    unverified_count: int
