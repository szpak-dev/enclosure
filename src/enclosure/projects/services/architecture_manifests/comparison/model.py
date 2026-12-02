from enum import StrEnum
from typing import Annotated, Literal

from modwire.application import (
    CapabilityCoverage,
    InventoryCoverage,
    SourceParameter,
    SourceTypeNode,
    SourceTypeObservation,
    SourceUnsupportedParameter,
)
from pydantic import BaseModel, ConfigDict, Field, RootModel

from enclosure.diagrams.services.contracts.structure.model import ArchitectureTypeReference, ParameterContract


class ArchitectureDifferenceKind(StrEnum):
    TYPE = "type"
    PARAMETERS = "parameters"


class ArchitectureStructuralDifference(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")

    kind: ArchitectureDifferenceKind = Field(
        description="Discriminator selecting the structural assertion, difference, or finding variant."
    )
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )


class ArchitectureTypeDifference(ArchitectureStructuralDifference, frozen=True):
    kind: Literal[ArchitectureDifferenceKind.TYPE] = Field(
        default=ArchitectureDifferenceKind.TYPE,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    expected: ArchitectureTypeReference = Field(description="Accepted named type subtree at the differing coordinate.")
    observed: SourceTypeNode = Field(description="Observed type node, preserving its form and ordered child nodes.")


class ArchitectureParameterDifference(ArchitectureStructuralDifference, frozen=True):
    kind: Literal[ArchitectureDifferenceKind.PARAMETERS] = Field(
        default=ArchitectureDifferenceKind.PARAMETERS,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    expected: tuple[ParameterContract, ...] = Field(description="Accepted ordered parameter names and named types.")
    observed: tuple[SourceParameter | SourceUnsupportedParameter, ...] = Field(
        description="Observed ordered parameters, preserving binding forms and type observations."
    )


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
    UNVERIFIED_INVENTORY = "unverified_inventory"
    UNSUPPORTED_PARAMETER = "unsupported_parameter"


class ArchitectureFinding(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")

    kind: ArchitectureFindingKind = Field(
        description="Discriminator selecting the structural assertion, difference, or finding variant."
    )


class ArchitectureMissingFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.MISSING] = Field(
        default=ArchitectureFindingKind.MISSING,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    assertion_id: str = Field(description="Accepted assertion whose observed structure produced this finding.")
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )


class ArchitectureDuplicateFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.DUPLICATE] = Field(
        default=ArchitectureFindingKind.DUPLICATE,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    assertion_id: str = Field(description="Accepted assertion whose observed structure produced this finding.")
    observed_ids: tuple[str, ...] = Field(
        description="Stable identities of observations ambiguously matching one accepted assertion."
    )


class ArchitectureMismatchFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.MISMATCHED] = Field(
        default=ArchitectureFindingKind.MISMATCHED,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    assertion_id: str = Field(description="Accepted assertion whose observed structure produced this finding.")
    differences: tuple[ArchitectureDifferenceDocument, ...] = Field(
        description="Typed differences between the accepted signature and observed source structure."
    )


class ArchitectureUnexpectedFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNEXPECTED] = Field(
        default=ArchitectureFindingKind.UNEXPECTED,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    observed_id: str = Field(description="Stable identity of the undeclared observed file or class.")
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )


class ArchitectureUnverifiedFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNVERIFIED] = Field(
        default=ArchitectureFindingKind.UNVERIFIED,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )
    capabilities: tuple[CapabilityCoverage, ...] = Field(
        description="Producer capability coverage that prevents verification at this coordinate."
    )


class ArchitectureMissingTypeFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.MISSING_TYPE] = Field(
        default=ArchitectureFindingKind.MISSING_TYPE,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    assertion_id: str = Field(description="Accepted assertion whose observed structure produced this finding.")
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )
    expected: ArchitectureTypeReference = Field(description="Accepted named type required at this coordinate.")
    observed: SourceTypeNode = Field(description="Observed absent-type node for the required annotation.")


class ArchitectureUnsupportedTypeFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNSUPPORTED_TYPE] = Field(
        default=ArchitectureFindingKind.UNSUPPORTED_TYPE,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    assertion_id: str = Field(description="Accepted assertion whose observed structure produced this finding.")
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )
    observed: SourceTypeObservation = Field(
        description="Complete source type observation whose form exceeds the accepted named-type contract."
    )


class ArchitectureInventoryUnverifiedFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNVERIFIED_INVENTORY] = Field(
        default=ArchitectureFindingKind.UNVERIFIED_INVENTORY,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )
    inventory: InventoryCoverage = Field(
        description="Local inventory completeness and the limitations preventing a conformance claim."
    )


class ArchitectureUnsupportedParameterFinding(ArchitectureFinding, frozen=True):
    kind: Literal[ArchitectureFindingKind.UNSUPPORTED_PARAMETER] = Field(
        default=ArchitectureFindingKind.UNSUPPORTED_PARAMETER,
        description="Discriminator selecting the structural assertion, difference, or finding variant.",
    )
    assertion_id: str = Field(description="Accepted assertion whose observed structure produced this finding.")
    coordinate: str = Field(
        description="Exact source or signature location to which this finding or difference applies."
    )
    observed: SourceParameter | SourceUnsupportedParameter = Field(
        description="Source parameter whose unsupported or non-named binding prevents exact signature verification."
    )


class ArchitectureFindingDocument(
    RootModel[
        Annotated[
            ArchitectureMissingFinding
            | ArchitectureDuplicateFinding
            | ArchitectureMismatchFinding
            | ArchitectureUnexpectedFinding
            | ArchitectureUnverifiedFinding
            | ArchitectureMissingTypeFinding
            | ArchitectureUnsupportedTypeFinding
            | ArchitectureInventoryUnverifiedFinding
            | ArchitectureUnsupportedParameterFinding,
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
        | ArchitectureInventoryUnverifiedFinding
        | ArchitectureUnsupportedParameterFinding
    ) = Field(discriminator="kind")


class ArchitectureComparisonConclusion(StrEnum):
    CONFORMS = "conforms"
    DOES_NOT_CONFORM = "does_not_conform"
    UNVERIFIED = "unverified"


class ArchitectureComparison(BaseModel, frozen=True):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(description="Version of the typed manifest or comparison serialization contract.")
    contract_digest: str = Field(description="Digest of the exact accepted manifest used for comparison.")
    source_digest: str = Field(description="Digest of the observed source inventory used for comparison.")
    conclusion: ArchitectureComparisonConclusion = Field(
        description="Conformance result; unverified means source observation cannot prove the accepted structure."
    )
    findings: tuple[ArchitectureFindingDocument, ...] = Field(
        description="Deterministically ordered structural failures and explicit unverified observations."
    )
    digest_algorithm: str = Field(description="Algorithm used to compute the canonical content digest.")
    digest: str = Field(description="Digest of the canonical typed document, excluding the digest field itself.")
    failed_count: int = Field(description="Number of findings that prove a structural contract violation.")
    unverified_count: int = Field(description="Number of findings that prevent conformance from being verified.")
