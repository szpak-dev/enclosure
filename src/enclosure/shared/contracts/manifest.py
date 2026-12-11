from functools import cached_property

from pydantic import BaseModel, ConfigDict, Field

from .architecture import (
    ArchitectureClassPlacement,
    ArchitectureContractCoverage,
    ArchitectureContractExclusionContract,
)
from .assertions import ArchitectureAssertionDocument, ArchitectureAssertionKind, ArchitectureAssertionReference
from .authoring import DiagramAuthoringContext
from .configuration import CorrespondenceConfiguration
from .correspondence import SourceScanPolicy
from .evidence import (
    DeclarationCoordinate,
    FactFacet,
    FilesystemScope,
    LanguageObservationScope,
    MemberCoordinate,
    NamedMemberCoordinate,
    ObservationScope,
    StructuralCoordinate,
)
from .identity import DigestAlgorithm, StructuralDocumentVersion
from .path import RelativeSourcePath
from .selection import OmittedDiagramFacet


class ArchitectureDiagramRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    diagram_id: str = Field(description="Identifier of the accepted source diagram.")
    diagram_revision: int = Field(description="Exact accepted revision of the source diagram.")


class ArchitectureContractManifestUnit(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(description="Stable contract-unit identifier within the publication.")
    source_root: RelativeSourcePath = Field(description="Normalized project-relative source root governed by the unit.")
    file_scan_policy: SourceScanPolicy = Field(description="Explicit language-independent file observation policy.")
    coverage: ArchitectureContractCoverage = Field(
        description="Whether comparison verifies declared elements only or also rejects undeclared files and classes."
    )
    diagram_revisions: tuple[ArchitectureDiagramRevision, ...] = Field(
        description="Exact diagram revisions compiled into this contract unit."
    )
    placements: tuple[ArchitectureClassPlacement, ...] = Field(
        description="Accepted explicit mappings from class elements to file elements."
    )
    exclusions: tuple[ArchitectureContractExclusionContract, ...] = Field(
        description="Unit-relative paths excluded from coverage with their accepted rationale."
    )
    correspondence: CorrespondenceConfiguration = Field(description="Pinned scope and correspondence configuration.")
    authoring: DiagramAuthoringContext = Field(description="Exact authoring context compiled into this unit.")
    omitted_facets: tuple[OmittedDiagramFacet, ...] = Field(
        description="Explicit revision-scoped omitted requirements."
    )
    assertions: tuple[ArchitectureAssertionDocument, ...] = Field(
        description="Typed file, class, property, and method assertions compiled from accepted diagrams."
    )

    def coordinates(self) -> dict[ArchitectureAssertionReference, StructuralCoordinate]:
        return self.coordinates_by_assertion

    @cached_property
    def file_scope(self) -> FilesystemScope:
        return FilesystemScope(root=self.source_root, scan_policy=self.file_scan_policy)

    @cached_property
    def coordinates_by_assertion(self) -> dict[ArchitectureAssertionReference, StructuralCoordinate]:
        coordinates: dict[ArchitectureAssertionReference, StructuralCoordinate] = {}
        files = {
            (item.diagram_id, item.element_id): item.path
            for document in self.assertions
            if (item := document.root).kind == ArchitectureAssertionKind.FILE
        }
        placements = {(item.class_diagram_id, item.class_element_id): item for item in self.placements}
        for document in self.assertions:
            assertion = document.root
            if assertion.kind == ArchitectureAssertionKind.FILE:
                coordinates[assertion.reference()] = StructuralCoordinate(
                    scope=ObservationScope(self.file_scope),
                    path=assertion.path,
                    owners=(),
                    member=MemberCoordinate(DeclarationCoordinate()),
                    facet=FactFacet.FILE,
                )
            elif assertion.kind == ArchitectureAssertionKind.COVERAGE:
                coordinates[assertion.reference()] = StructuralCoordinate(
                    scope=ObservationScope(self.file_scope),
                    path=assertion.root,
                    owners=(),
                    member=MemberCoordinate(DeclarationCoordinate()),
                    facet=FactFacet.FILE,
                )
            elif assertion.kind == ArchitectureAssertionKind.CLASS:
                placement = placements[(assertion.diagram_id, assertion.element_id)]
                coordinates[assertion.reference()] = StructuralCoordinate(
                    scope=ObservationScope(LanguageObservationScope(scope_key=placement.scope_key)),
                    path=files[(placement.tree_diagram_id, placement.file_element_id)],
                    owners=(*placement.source_owner, assertion.name),
                    member=MemberCoordinate(DeclarationCoordinate()),
                    facet=FactFacet.DECLARATION_NAME,
                )
        for document in self.assertions:
            assertion = document.root
            if assertion.kind == ArchitectureAssertionKind.PROPERTY:
                coordinates[assertion.reference()] = coordinates[ArchitectureAssertionReference(assertion.owner)].at(
                    FactFacet.PROPERTY_NAME, MemberCoordinate(NamedMemberCoordinate(name=assertion.name))
                )
            elif assertion.kind == ArchitectureAssertionKind.METHOD:
                coordinates[assertion.reference()] = coordinates[ArchitectureAssertionReference(assertion.owner)].at(
                    FactFacet.OPERATION_NAME, MemberCoordinate(NamedMemberCoordinate(name=assertion.operation.name))
                )
        return coordinates


class ArchitectureManifestContent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: StructuralDocumentVersion = Field(
        description="Version of the typed manifest or comparison serialization contract."
    )
    project_id: str = Field(description="Project that owns the accepted architecture publication.")
    publication_id: str = Field(description="Immutable architecture publication from which the manifest was compiled.")
    publication_version: int = Field(description="Monotonically increasing architecture publication version.")
    publication_revision: str = Field(description="Canonical revision of the accepted architecture publication.")
    units: tuple[ArchitectureContractManifestUnit, ...] = Field(
        description="Compiled contract units with exact placements and structural assertions."
    )
    digest_algorithm: DigestAlgorithm = Field(description="Algorithm used to compute the canonical content digest.")


class ArchitectureContractManifest(ArchitectureManifestContent):
    digest: str = Field(
        min_length=1, description="Digest of the canonical typed document, excluding the digest field itself."
    )
