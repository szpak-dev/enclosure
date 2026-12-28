from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel, field_serializer

from .architecture import ArchitectureInventory
from .assertions import ArchitectureAssertionReference
from .correspondence import UnverifiedReason
from .evidence import CorrespondenceProvenance, EvidenceReference, FactValue, InventoryEvidence, StructuralCoordinate
from .identity import ConformanceInputRevision, DigestAlgorithm, StructuralDocumentVersion
from .selection import OmittedDiagramFacet


class ArchitectureStructuralDifference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    coordinate: StructuralCoordinate = Field(description="Exact structural facet that differs.")
    expected: FactValue = Field(description="Universal fact required by the accepted view.")
    observed: FactValue = Field(description="Contradictory universal fact established by source evidence.")


class ArchitectureDifferenceDocument(RootModel[ArchitectureStructuralDifference]):
    model_config = ConfigDict(frozen=True)


class ArchitectureFindingKind(StrEnum):
    MISSING = "missing"
    MISMATCHED = "mismatched"
    UNEXPECTED = "unexpected"
    UNVERIFIED = "unverified"


class ArchitectureFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent assertion or coverage assertion producing this finding."
    )
    coordinate: StructuralCoordinate = Field(description="Exact file, declaration, member and facet being evaluated.")
    provenance: CorrespondenceProvenance = Field(
        description="Pinned inputs and source evidence supporting the finding."
    )


class ArchitectureMissingFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.MISSING] = Field(
        default=ArchitectureFindingKind.MISSING, description="Proven absence in a complete local inventory."
    )
    inventory: InventoryEvidence = Field(description="Complete local inventory proving this absence.")


class ArchitectureMismatchFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.MISMATCHED] = Field(
        default=ArchitectureFindingKind.MISMATCHED, description="A proven contradiction of an asserted fact."
    )
    differences: tuple[ArchitectureDifferenceDocument, ...] = Field(
        description="Established universal facts contradicting the requirement."
    )


class ArchitectureUnexpectedFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.UNEXPECTED] = Field(
        default=ArchitectureFindingKind.UNEXPECTED,
        description="Observed structure outside the closed accepted inventory.",
    )
    observed: EvidenceReference = Field(description="Capture-local identity of the unexpected observation.")
    inventory: InventoryEvidence = Field(description="Local inventory governing the closed coverage requirement.")


class ArchitectureUnverifiedFinding(ArchitectureFinding):
    kind: Literal[ArchitectureFindingKind.UNVERIFIED] = Field(
        default=ArchitectureFindingKind.UNVERIFIED, description="Evidence does not establish a conformance verdict."
    )
    reason: UnverifiedReason = Field(description="Explicit reason this asserted fact cannot be verified.")
    detail: str = Field(description="Concrete limitation affecting this coordinate.")
    observations: tuple[EvidenceReference, ...] = Field(
        description="Relevant competing or incomplete source observations."
    )


class ArchitectureFindingDocument(
    RootModel[
        Annotated[
            ArchitectureMissingFinding
            | ArchitectureMismatchFinding
            | ArchitectureUnexpectedFinding
            | ArchitectureUnverifiedFinding,
            Field(discriminator="kind"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class AssertionStatus(StrEnum):
    VERIFIED = "verified"
    MISMATCHED = "mismatched"
    UNVERIFIED = "unverified"


class AssertionRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference
    coordinate: StructuralCoordinate


class AssertionReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference = Field(
        description="Independent assertion checked by this receipt."
    )
    coordinate: StructuralCoordinate = Field(description="The single asserted structural facet checked.")
    status: AssertionStatus = Field(description="Evidence-backed result for this asserted coordinate.")
    provenance: CorrespondenceProvenance = Field(
        description="Exact inputs, mappings and evidence establishing the result."
    )


class StructuralEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    receipts: tuple[AssertionReceipt, ...] = Field(description="One receipt for each asserted coordinate evaluated.")
    findings: tuple[ArchitectureFindingDocument, ...] = Field(
        description="Contradictions and explicit verification limitations."
    )


class ExcludedCharacteristic(StrEnum):
    NULLABILITY = "nullability"
    PRESENCE = "presence"
    NUMERIC_RANGE = "numeric_range"
    PRECISION = "precision"
    MUTABILITY = "mutability"
    PERMITTED_VALUES = "permitted_values"
    VISIBILITY = "visibility"
    MODIFIERS = "modifiers"
    INHERITANCE = "inheritance"
    RELATIONSHIPS = "relationships"
    RUNTIME_BEHAVIOR = "runtime_behavior"


class OmittedAssertion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    assertion_reference: ArchitectureAssertionReference = Field(description="Independent view owning the omission.")
    coordinate: StructuralCoordinate = Field(description="Exact source facet excluded from the comparison.")
    omission: OmittedDiagramFacet = Field(description="Original revision-pinned diagram facet and accepted reason.")


class ArchitectureInventoryCounts(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    observed_files: int = Field(ge=0, description="Distinct files observed after policy exclusions.")
    declared_files: int = Field(ge=0, description="Distinct paths required across the accepted TreeViews.")
    observed_declarations: int = Field(
        ge=0, description="Distinct source declarations established across the inventory."
    )
    bound_declarations: int = Field(ge=0, description="Distinct declarations bound to at least one class view.")
    file_only_files: int = Field(ge=0, description="Observed assets explicitly governed by file checks only.")
    excluded_files: int = Field(ge=0, description="Observed files removed by explicit path or directory exclusions.")


class AssertionScopeSummary(BaseModel):
    inventory: ArchitectureInventory = Field(description="Publication scope including asset and exclusion reasons.")
    inventory_counts: ArchitectureInventoryCounts = Field(
        description="Distinct inventory totals across all accepted units."
    )
    model_config = ConfigDict(extra="forbid", frozen=True)
    omitted_assertions: tuple[OmittedAssertion, ...] = Field(
        description="Explicitly omitted type and result facets; none is reported as verified."
    )
    excluded_characteristics: frozenset[ExcludedCharacteristic] = Field(
        description="Characteristics outside universal structural conformance."
    )

    @field_serializer("excluded_characteristics")
    def serialize_excluded_characteristics(
        self, values: frozenset[ExcludedCharacteristic]
    ) -> tuple[ExcludedCharacteristic, ...]:
        return tuple(sorted(values))


class ArchitectureComparisonConclusion(StrEnum):
    CONFORMS = "conforms"
    DOES_NOT_CONFORM = "does_not_conform"
    UNVERIFIED = "unverified"


class ArchitectureComparisonContent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: StructuralDocumentVersion = Field(description="Version of the universal comparison document.")
    inputs: ConformanceInputRevision = Field(description="Complete immutable input identity for this evaluation.")
    conclusion: ArchitectureComparisonConclusion = Field(
        description="Overall structural result; contradictions take precedence over unknowns."
    )
    receipts: tuple[AssertionReceipt, ...] = Field(
        description="Deterministically ordered receipts for asserted coordinates."
    )
    findings: tuple[ArchitectureFindingDocument, ...] = Field(
        description="Deterministically ordered contradictions and verification limitations."
    )
    scope: AssertionScopeSummary = Field(
        description="Explicit omissions and characteristics excluded from the verdict."
    )
    digest_algorithm: DigestAlgorithm = Field(description="Digest algorithm identifying the canonical document.")
    failed_count: int = Field(description="Number of findings establishing contradictions.")
    unverified_count: int = Field(description="Number of findings preventing verification.")


class ArchitectureComparison(ArchitectureComparisonContent):
    digest: str = Field(min_length=1, description="Digest of the canonical comparison content.")
