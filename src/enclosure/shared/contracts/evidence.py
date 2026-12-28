from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from typing import Annotated, Literal, Self

from modwire.application import (
    CapabilityCoverage,
    DeclarationIdentity,
    InventoryStatus,
    QueryableCodeMap,
    SourceClassMethod,
    SourceClassProperty,
    SourceDeclaration,
    SourceObservation,
    SourceTypeNode,
    SourceTypeObservation,
)
from pydantic import BaseModel, ConfigDict, Field, JsonValue, RootModel

from .architecture import ArchitectureContractExclusionContract
from .correspondence import LanguageScope, ProfileRevision, RuleRevision, SourceScan, SourceScanPolicy, UnverifiedReason
from .identity import ConformanceInputRevision, SourceCaptureRevision
from .path import RelativeSourcePath
from .universal import TypeReference


class FactFacet(StrEnum):
    FILE = "file"
    DECLARATION_NAME = "declaration_name"
    PROPERTY_NAME = "property_name"
    PROPERTY_TYPE = "property_type"
    OPERATION_NAME = "operation_name"
    PARAMETERS = "parameters"
    PARAMETER_TYPE = "parameter_type"
    RESULT = "result"
    RESULT_TYPE = "result_type"


class FilesystemEntryKind(StrEnum):
    REGULAR_FILE = "regular_file"
    DIRECTORY = "directory"
    SYMLINK = "symlink"


class InventoryCompleteness(StrEnum):
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"


class ContentDigestKind(StrEnum):
    KNOWNCONTENTDIGEST = "KnownContentDigest"
    NOFILECONTENT = "NoFileContent"
    UNAVAILABLECONTENTDIGEST = "UnavailableContentDigest"


class ObservationScopeKind(StrEnum):
    FILESYSTEMSCOPE = "FilesystemScope"
    LANGUAGEOBSERVATIONSCOPE = "LanguageObservationScope"


class MemberCoordinateKind(StrEnum):
    DECLARATIONCOORDINATE = "DeclarationCoordinate"
    NAMEDMEMBERCOORDINATE = "NamedMemberCoordinate"
    PARAMETERCOORDINATE = "ParameterCoordinate"


class FactValueKind(StrEnum):
    NAMEFACT = "NameFact"
    TYPEFACT = "TypeFact"
    PARAMETERSFACT = "ParametersFact"
    RESULTFACT = "ResultFact"
    EXISTENCEFACT = "ExistenceFact"


class DeclarationCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[MemberCoordinateKind.DECLARATIONCOORDINATE] = Field(
        default=MemberCoordinateKind.DECLARATIONCOORDINATE, description="Selects the DeclarationCoordinate variant."
    )


class ExistenceFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[FactValueKind.EXISTENCEFACT] = Field(
        default=FactValueKind.EXISTENCEFACT, description="Selects the ExistenceFact variant."
    )
    present: bool = Field(description="Present carried by ExistenceFact.")


class FilesystemScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ObservationScopeKind.FILESYSTEMSCOPE] = Field(
        default=ObservationScopeKind.FILESYSTEMSCOPE, description="Selects the FilesystemScope variant."
    )
    root: RelativeSourcePath = Field(description="Workspace-relative root of the file observation.")
    scan_policy: SourceScanPolicy = Field(description="Exact traversal policy defining this file observation scope.")


class FileObservationRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: FilesystemScope = Field(description="Exact root and policy observed by Modwire.")
    digest: str = Field(description="Producer-owned content identity for this file observation.")
    files_excluded: int = Field(ge=0, description="Number of files excluded by the producer during traversal.")
    completeness: InventoryCompleteness = Field(description="Whether the observation establishes full file coverage.")
    directories_pruned: int = Field(description="Producer pruning count affecting negative inventory proof.")


class KnownContentDigest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ContentDigestKind.KNOWNCONTENTDIGEST] = Field(
        default=ContentDigestKind.KNOWNCONTENTDIGEST, description="Selects the KnownContentDigest variant."
    )
    value: str = Field(description="Value carried by KnownContentDigest.")


class LanguageObservationScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ObservationScopeKind.LANGUAGEOBSERVATIONSCOPE] = Field(
        default=ObservationScopeKind.LANGUAGEOBSERVATIONSCOPE,
        description="Selects the LanguageObservationScope variant.",
    )
    scope_key: str = Field(description="Scope key carried by LanguageObservationScope.")


class NameFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[FactValueKind.NAMEFACT] = Field(
        default=FactValueKind.NAMEFACT, description="Selects the NameFact variant."
    )
    name: str = Field(description="Name carried by NameFact.")


class NamedMemberCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[MemberCoordinateKind.NAMEDMEMBERCOORDINATE] = Field(
        default=MemberCoordinateKind.NAMEDMEMBERCOORDINATE, description="Selects the NamedMemberCoordinate variant."
    )
    name: str = Field(description="Name carried by NamedMemberCoordinate.")


class NoFileContent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ContentDigestKind.NOFILECONTENT] = Field(
        default=ContentDigestKind.NOFILECONTENT, description="Selects the NoFileContent variant."
    )


class ParameterCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[MemberCoordinateKind.PARAMETERCOORDINATE] = Field(
        default=MemberCoordinateKind.PARAMETERCOORDINATE, description="Selects the ParameterCoordinate variant."
    )
    operation: str = Field(description="Operation carried by ParameterCoordinate.")
    position: int = Field(ge=0, description="Position carried by ParameterCoordinate.")


class ParametersFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[FactValueKind.PARAMETERSFACT] = Field(
        default=FactValueKind.PARAMETERSFACT, description="Selects the ParametersFact variant."
    )
    names: tuple[str, ...] = Field(description="Names carried by ParametersFact.")


class ResultFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[FactValueKind.RESULTFACT] = Field(
        default=FactValueKind.RESULTFACT, description="Selects the ResultFact variant."
    )
    has_value: bool = Field(description="Has value carried by ResultFact.")


@dataclass(frozen=True)
class CodeMapIndex:
    declarations: tuple[SourceDeclaration, ...]
    by_identity: dict[DeclarationIdentity, SourceDeclaration]
    paths: dict[DeclarationIdentity, RelativeSourcePath]
    owner_paths: dict[DeclarationIdentity, tuple[str, ...]]
    inventories: dict[RelativeSourcePath, InventoryStatus]

    def path(self, identity: DeclarationIdentity) -> RelativeSourcePath:
        return self.paths[identity]

    def owners(self, identity: DeclarationIdentity) -> tuple[str, ...]:
        return self.owner_paths[identity]

    def properties(self, owner: DeclarationIdentity) -> tuple[SourceClassProperty, ...]:
        return self.by_identity[owner].properties

    def methods(self, owner: DeclarationIdentity) -> tuple[SourceClassMethod, ...]:
        declaration = self.by_identity[owner]
        return (*declaration.methods, *declaration.abstract_methods)


@dataclass(frozen=True)
class ScopedCodeMapObservation:
    scan: SourceScan
    observation: SourceObservation
    code_map: QueryableCodeMap
    index: CodeMapIndex

    def capabilities(self) -> tuple[CapabilityCoverage, ...]:
        return self.code_map.code_map.producer.capabilities


class TypeFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[FactValueKind.TYPEFACT] = Field(
        default=FactValueKind.TYPEFACT, description="Selects the TypeFact variant."
    )
    reference: TypeReference = Field(description="Reference carried by TypeFact.")


class UnavailableContentDigest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ContentDigestKind.UNAVAILABLECONTENTDIGEST] = Field(
        default=ContentDigestKind.UNAVAILABLECONTENTDIGEST, description="Selects the UnavailableContentDigest variant."
    )
    reason: UnverifiedReason = Field(description="Reason carried by UnavailableContentDigest.")


class ContentDigest(
    RootModel[Annotated[KnownContentDigest | NoFileContent | UnavailableContentDigest, Field(discriminator="kind")]]
):
    model_config = ConfigDict(frozen=True)


class FilesystemEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    path: RelativeSourcePath = Field(description="Path carried by FilesystemEntry.")
    kind: FilesystemEntryKind = Field(description="Kind carried by FilesystemEntry.")
    content_digest: ContentDigest = Field(description="Content digest carried by FilesystemEntry.")


class ObservationScope(RootModel[Annotated[FilesystemScope | LanguageObservationScope, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class MemberCoordinate(
    RootModel[
        Annotated[DeclarationCoordinate | NamedMemberCoordinate | ParameterCoordinate, Field(discriminator="kind")]
    ]
):
    model_config = ConfigDict(frozen=True)


class StructuralCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: ObservationScope = Field(description="Scope carried by StructuralCoordinate.")
    path: RelativeSourcePath = Field(description="Path carried by StructuralCoordinate.")
    owners: tuple[str, ...] = Field(description="Owners carried by StructuralCoordinate.")
    member: MemberCoordinate = Field(description="Member carried by StructuralCoordinate.")
    facet: FactFacet = Field(description="Facet carried by StructuralCoordinate.")

    def at(self, facet: FactFacet, member: MemberCoordinate) -> Self:
        return StructuralCoordinate(scope=self.scope, path=self.path, owners=self.owners, member=member, facet=facet)


class ObservationIdentity(RootModel[DeclarationIdentity | RelativeSourcePath]):
    model_config = ConfigDict(frozen=True)


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    capture_digest: str = Field(description="Capture digest carried by EvidenceReference.")
    coordinate: StructuralCoordinate = Field(description="Coordinate carried by EvidenceReference.")
    observation: ObservationIdentity = Field(
        description="Typed Modwire declaration identity or the observed file path."
    )


@dataclass(frozen=True)
class TypeUse:
    observation: SourceTypeObservation
    reference: EvidenceReference
    child_path: tuple[int, ...]

    def node(self) -> SourceTypeNode:
        return self.observation.node_at(self.child_path)

    def child(self, position: int) -> "TypeUse":
        return TypeUse(self.observation, self.reference, (*self.child_path, position))


class CorrespondenceProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    inputs: ConformanceInputRevision = Field(description="Inputs carried by CorrespondenceProvenance.")
    profiles: tuple[ProfileRevision, ...] = Field(description="Profiles carried by CorrespondenceProvenance.")
    rules: tuple[RuleRevision, ...] = Field(description="Rules carried by CorrespondenceProvenance.")
    nominal_binding_ids: tuple[str, ...] = Field(description="Nominal binding ids carried by CorrespondenceProvenance.")
    source_evidence: tuple[EvidenceReference, ...] = Field(
        description="Source evidence carried by CorrespondenceProvenance."
    )


class InventoryEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    root: RelativeSourcePath = Field(description="Root carried by InventoryEvidence.")
    coordinate: StructuralCoordinate = Field(description="Coordinate carried by InventoryEvidence.")
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Exclusions carried by InventoryEvidence."
    )
    completeness: InventoryCompleteness = Field(description="Completeness carried by InventoryEvidence.")
    reasons: tuple[UnverifiedReason, ...] = Field(description="Reasons carried by InventoryEvidence.")


class FilesystemObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: FileObservationRevision = Field(description="Exact scope and producer identity of this observation.")
    entries: tuple[FilesystemEntry, ...] = Field(description="Entries carried by FilesystemObservation.")
    inventory: InventoryEvidence = Field(description="File coverage evidence for this root and scan policy.")

    @cached_property
    def entries_by_path(self) -> dict[RelativeSourcePath, FilesystemEntry]:
        return {entry.path: entry for entry in self.entries}


class UnresolvedFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    coordinate: StructuralCoordinate = Field(description="Coordinate carried by UnresolvedFact.")
    reason: UnverifiedReason = Field(description="Reason carried by UnresolvedFact.")
    detail: str = Field(description="Detail carried by UnresolvedFact.")
    provenance: CorrespondenceProvenance = Field(description="Provenance carried by UnresolvedFact.")


class FactValue(
    RootModel[Annotated[NameFact | TypeFact | ParametersFact | ResultFact | ExistenceFact, Field(discriminator="kind")]]
):
    model_config = ConfigDict(frozen=True)


class UniversalFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    coordinate: StructuralCoordinate = Field(description="Coordinate carried by UniversalFact.")
    value: FactValue = Field(description="Value carried by UniversalFact.")


class EstablishedFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    fact: UniversalFact = Field(description="Fact carried by EstablishedFact.")
    provenance: CorrespondenceProvenance = Field(description="Provenance carried by EstablishedFact.")


@dataclass(frozen=True)
class EvidenceContext:
    inputs: ConformanceInputRevision

    def provenance(
        self,
        facts: tuple[EstablishedFact, ...],
        unresolved: tuple[UnresolvedFact, ...],
    ) -> CorrespondenceProvenance:
        return self.merge(tuple(item.provenance for item in (*facts, *unresolved)))

    def merge(self, provenances: tuple[CorrespondenceProvenance, ...]) -> CorrespondenceProvenance:
        return CorrespondenceProvenance(
            inputs=self.inputs,
            profiles=tuple(
                sorted({p for item in provenances for p in item.profiles}, key=lambda p: p.model_dump_json())
            ),
            rules=tuple(sorted({r for item in provenances for r in item.rules}, key=lambda r: r.model_dump_json())),
            nominal_binding_ids=tuple(sorted({id for item in provenances for id in item.nominal_binding_ids})),
            source_evidence=tuple(
                sorted(
                    {ref for item in provenances for ref in item.source_evidence}, key=lambda ref: ref.model_dump_json()
                )
            ),
        )


@dataclass(frozen=True)
class SourceEvidence:
    inputs: ConformanceInputRevision
    filesystems: tuple[FilesystemObservation, ...]
    captures: tuple[ScopedCodeMapObservation, ...]
    scopes: tuple[LanguageScope, ...]

    @cached_property
    def scans(self) -> dict[SourceScan, ScopedCodeMapObservation]:
        return {capture.scan: capture for capture in self.captures}

    def capture(self, scan: SourceScan) -> ScopedCodeMapObservation:
        return self.scans[scan]

    @cached_property
    def revisions(self) -> dict[str, SourceCaptureRevision]:
        return {revision.scope_key: revision for revision in self.inputs.captures}

    @cached_property
    def filesystems_by_scope(self) -> dict[FilesystemScope, FilesystemObservation]:
        return {observation.revision.scope: observation for observation in self.filesystems}

    @cached_property
    def declarations_by_observation(self) -> dict[tuple[str, ObservationIdentity], tuple[str, DeclarationIdentity]]:
        return {
            (self.revisions[scope.key].digest, ObservationIdentity(declaration.declaration_id)): (
                scope.language,
                declaration.declaration_id,
            )
            for scope in self.scopes
            for declaration in self.capture(scope.scan()).index.declarations
        }


class EvidencePayloadSchema(StrEnum):
    FILESYSTEM_ENTRY_V1 = "filesystem-entry-v1"
    MODWIRE_CODE_MAP_V20 = "modwire-code-map-v20"


class SourceEvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    reference: EvidenceReference = Field(description="Reference carried by SourceEvidenceRecord.")
    producer_schema: EvidencePayloadSchema = Field(description="Producer schema carried by SourceEvidenceRecord.")
    payload: dict[str, JsonValue] = Field(description="Payload carried by SourceEvidenceRecord.")


class ArchitectureEvidencePage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: str = Field(description="Revision carried by ArchitectureEvidencePage.")
    offset: int = Field(ge=0, description="Offset carried by ArchitectureEvidencePage.")
    limit: int = Field(ge=0, description="Limit carried by ArchitectureEvidencePage.")
    total: int = Field(ge=0, description="Total carried by ArchitectureEvidencePage.")
    items: tuple[SourceEvidenceRecord, ...] = Field(description="Items carried by ArchitectureEvidencePage.")
    has_more: bool = Field(description="Has more carried by ArchitectureEvidencePage.")
    next_offset: int = Field(ge=0, description="Next offset carried by ArchitectureEvidencePage.")


class ProjectionResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    inputs: ConformanceInputRevision = Field(description="Inputs carried by ProjectionResult.")
    established: tuple[EstablishedFact, ...] = Field(description="Established carried by ProjectionResult.")
    unresolved: tuple[UnresolvedFact, ...] = Field(description="Unresolved carried by ProjectionResult.")
    inventories: tuple[InventoryEvidence, ...] = Field(description="Inventories carried by ProjectionResult.")

    @cached_property
    def established_by_coordinate(self) -> dict[StructuralCoordinate, tuple[EstablishedFact, ...]]:
        grouped: dict[StructuralCoordinate, list[EstablishedFact]] = {}
        for item in self.established:
            coordinate = item.fact.coordinate
            if coordinate not in grouped:
                grouped[coordinate] = []
            grouped[coordinate].append(item)
        return {coordinate: tuple(items) for coordinate, items in grouped.items()}

    @cached_property
    def unresolved_by_coordinate(self) -> dict[StructuralCoordinate, tuple[UnresolvedFact, ...]]:
        grouped: dict[StructuralCoordinate, list[UnresolvedFact]] = {}
        for item in self.unresolved:
            if item.coordinate not in grouped:
                grouped[item.coordinate] = []
            grouped[item.coordinate].append(item)
        return {coordinate: tuple(items) for coordinate, items in grouped.items()}

    @cached_property
    def inventories_by_coordinate(self) -> dict[StructuralCoordinate, tuple[InventoryEvidence, ...]]:
        grouped: dict[StructuralCoordinate, list[InventoryEvidence]] = {}
        for item in self.inventories:
            if item.coordinate not in grouped:
                grouped[item.coordinate] = []
            grouped[item.coordinate].append(item)
        return {coordinate: tuple(items) for coordinate, items in grouped.items()}

    def facts_at(self, coordinate: StructuralCoordinate) -> tuple[EstablishedFact, ...]:
        return self.established_by_coordinate[coordinate] if coordinate in self.established_by_coordinate else ()

    def unresolved_at(self, coordinate: StructuralCoordinate) -> tuple[UnresolvedFact, ...]:
        return self.unresolved_by_coordinate[coordinate] if coordinate in self.unresolved_by_coordinate else ()

    def inventories_at(self, coordinate: StructuralCoordinate) -> tuple[InventoryEvidence, ...]:
        return self.inventories_by_coordinate[coordinate] if coordinate in self.inventories_by_coordinate else ()

    @cached_property
    def context(self) -> EvidenceContext:
        return EvidenceContext(self.inputs)

    def provenance(
        self,
        facts: tuple[EstablishedFact, ...],
        unresolved: tuple[UnresolvedFact, ...],
    ) -> CorrespondenceProvenance:
        return self.context.provenance(facts, unresolved)
