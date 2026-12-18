import json
from dataclasses import dataclass
from hashlib import sha256

from modwire.application import FileObservation, SourceClassMethod, SourceClassProperty, SourceDeclaration
from pydantic import JsonValue, TypeAdapter
from wireup import injectable

from .....shared.contracts.comparison import ArchitectureComparison, ArchitectureFindingKind
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import (
    ContentDigest,
    DeclarationCoordinate,
    EvidencePayloadSchema,
    EvidenceReference,
    FactFacet,
    FileObservationRevision,
    FilesystemEntry,
    FilesystemEntryKind,
    FilesystemObservation,
    FilesystemScope,
    InventoryCompleteness,
    InventoryEvidence,
    KnownContentDigest,
    LanguageObservationScope,
    MemberCoordinate,
    ObservationIdentity,
    ObservationScope,
    ScopedCodeMapObservation,
    SourceEvidence,
    SourceEvidenceRecord,
    StructuralCoordinate,
)
from .....shared.contracts.identity import ConformanceInputRevision, SourceCaptureRevision
from .....shared.contracts.manifest import ArchitectureContractManifest, ArchitectureContractManifestUnit
from .....shared.contracts.path import RelativeSourcePath
from ....errors import ProjectsError
from ...reports.adapters.architecture import ArchitectureAdapter
from ...reports.model import ArchitectureSource
from ..correspondence.catalogue.runtime import ConformanceRuntimeIdentityService


@injectable
@dataclass(frozen=True)
class ArchitectureEvidenceService:
    architecture: ArchitectureAdapter
    runtime: ConformanceRuntimeIdentityService

    def digest(self, payload: JsonValue) -> str:
        return sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
        ).hexdigest()

    def observe(self, source: ArchitectureSource, manifest: ArchitectureContractManifest) -> SourceEvidence:
        runtime = self.runtime.capture()
        scopes = {scope for unit in manifest.units for scope in unit.correspondence.scopes}
        captures: list[ScopedCodeMapObservation] = []
        for scope in sorted(scopes, key=lambda item: item.model_dump_json()):
            observed = self.architecture.observe_scope(source, scope)
            code_map = self.architecture.code_map(source, observed)
            producer = code_map.code_map.code_map.producer
            producer_revision = self.digest(producer.model_dump_json())
            capabilities_digest = self.digest([item.model_dump_json() for item in producer.capabilities])
            scope_digest = self.digest(scope.model_dump_json())
            payload: dict[str, JsonValue] = {
                "scope_key": scope.key,
                "profile": scope.profile.model_dump_json(),
                "source_digest": observed.source_digest,
                "producer_revision": producer_revision,
                "capabilities_digest": capabilities_digest,
                "scope_digest": scope_digest,
            }
            revision = SourceCaptureRevision(
                scope_key=scope.key,
                profile=scope.profile,
                source_digest=observed.source_digest,
                producer_revision=producer_revision,
                capabilities_digest=capabilities_digest,
                scope_digest=scope_digest,
                digest=self.digest(payload),
            )
            captures.append(
                ScopedCodeMapObservation(
                    scope=scope, observation=observed.observation, code_map=code_map.code_map, revision=revision
                )
            )
        file_units: dict[FilesystemScope, list[ArchitectureContractManifestUnit]] = {}
        for unit in manifest.units:
            if unit.file_scope not in file_units:
                file_units[unit.file_scope] = []
            file_units[unit.file_scope].append(unit)
        filesystems = tuple(
            self.inventory(scope, self.architecture.observe_files(source, scope), tuple(file_units[scope]))
            for scope in sorted(file_units, key=FilesystemScope.model_dump_json)
        )
        filesystem_digest = self.digest([observation.revision.model_dump_json() for observation in filesystems])
        revisions = tuple(capture.revision for capture in captures)
        model_revision = manifest.units[0].authoring.model.revision
        configuration_digest = self.digest(sorted({unit.correspondence.digest for unit in manifest.units}))
        inputs = ConformanceInputRevision(
            manifest_digest=manifest.digest,
            model_revision=model_revision,
            configuration_digest=configuration_digest,
            filesystem_digest=filesystem_digest,
            captures=revisions,
            runtime=runtime,
            digest=self.digest(
                {
                    "manifest_digest": manifest.digest,
                    "model_revision": model_revision,
                    "configuration_digest": configuration_digest,
                    "filesystem_digest": filesystem_digest,
                    "captures": [revision.model_dump_json() for revision in revisions],
                    "runtime": runtime.model_dump_json(),
                }
            ),
        )
        return SourceEvidence(inputs=inputs, filesystems=filesystems, captures=tuple(captures))

    def verify(self, source: ArchitectureSource, evidence: SourceEvidence) -> None:
        if self.runtime.capture() != evidence.inputs.runtime:
            raise ProjectsError("Conformance runtime changed during evaluation.")
        for filesystem in evidence.filesystems:
            observed = self.architecture.observe_files(source, filesystem.revision.scope)
            if (
                observed.identity().digest != filesystem.revision.digest
                or observed.directories_pruned != filesystem.revision.directories_pruned
            ):
                raise ProjectsError("File inventory changed during conformance evaluation.")
        for capture in evidence.captures:
            observed = self.architecture.observe_scope(source, capture.scope)
            if observed.source_digest != capture.revision.source_digest:
                raise ProjectsError("Source inventory changed during conformance evaluation.")

    def inventory(
        self,
        scope: FilesystemScope,
        observation: FileObservation,
        units: tuple[ArchitectureContractManifestUnit, ...],
    ) -> FilesystemObservation:
        entries = tuple(
            FilesystemEntry(
                path=scope.root.join(RelativeSourcePath(entry.relative_path)),
                kind=FilesystemEntryKind.REGULAR_FILE,
                content_digest=ContentDigest(KnownContentDigest(value=entry.content_digest)),
            )
            for entry in observation.entries
        )
        complete = not scope.scan_policy.excluded_patterns and not observation.directories_pruned
        inventories = tuple(
            InventoryEvidence(
                root=unit.source_root,
                coordinate=StructuralCoordinate(
                    scope=ObservationScope(scope),
                    path=unit.source_root,
                    owners=(),
                    member=MemberCoordinate(DeclarationCoordinate()),
                    facet=FactFacet.FILE,
                ),
                exclusions=unit.exclusions,
                completeness=InventoryCompleteness.COMPLETE if complete else InventoryCompleteness.INCOMPLETE,
                reasons=() if complete else (UnverifiedReason.INCOMPLETE_INVENTORY,),
            )
            for unit in units
        )
        return FilesystemObservation(
            revision=FileObservationRevision(
                scope=scope, digest=observation.identity().digest, directories_pruned=observation.directories_pruned
            ),
            entries=entries,
            inventories=inventories,
        )

    def records(self, evidence: SourceEvidence, comparison: ArchitectureComparison) -> tuple[SourceEvidenceRecord, ...]:
        references = {reference for receipt in comparison.receipts for reference in receipt.provenance.source_evidence}
        for document in comparison.findings:
            references.update(document.root.provenance.source_evidence)
            if document.root.kind == ArchitectureFindingKind.UNEXPECTED:
                references.add(document.root.observed)
            elif document.root.kind == ArchitectureFindingKind.UNVERIFIED:
                references.update(document.root.observations)
        payloads: dict[
            tuple[str, ObservationScope, ObservationIdentity],
            tuple[EvidencePayloadSchema, FilesystemEntry | SourceDeclaration | SourceClassMethod | SourceClassProperty],
        ] = {
            (
                evidence.inputs.filesystem_digest,
                ObservationScope(filesystem.revision.scope),
                ObservationIdentity(entry.path),
            ): (
                EvidencePayloadSchema.FILESYSTEM_ENTRY_V1,
                entry,
            )
            for filesystem in evidence.filesystems
            for entry in filesystem.entries
        }
        for capture in evidence.captures:
            for file in capture.code_map.code_map.extraction.files.values():
                payloads.update(
                    (
                        (
                            capture.revision.digest,
                            ObservationScope(LanguageObservationScope(scope_key=capture.scope.key)),
                            ObservationIdentity(item.declaration_id),
                        ),
                        (EvidencePayloadSchema.MODWIRE_CODE_MAP_V19, item),
                    )
                    for item in (
                        *file.declarations,
                        *(
                            method
                            for owner in file.declarations
                            for method in (*owner.methods, *owner.abstract_methods)
                        ),
                        *(prop for owner in file.declarations for prop in owner.properties),
                    )
                )
        serializer = TypeAdapter(FilesystemEntry | SourceDeclaration | SourceClassMethod | SourceClassProperty)
        document = TypeAdapter(dict[str, JsonValue])
        return tuple(
            SourceEvidenceRecord(
                reference=reference,
                producer_schema=payloads[(reference.capture_digest, reference.coordinate.scope, reference.observation)][
                    0
                ],
                payload=document.validate_json(
                    serializer.dump_json(
                        payloads[(reference.capture_digest, reference.coordinate.scope, reference.observation)][1]
                    )
                ),
            )
            for reference in sorted(references, key=EvidenceReference.model_dump_json)
        )
