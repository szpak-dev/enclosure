import json
from dataclasses import dataclass
from hashlib import sha256

from pydantic import BaseModel, JsonValue, TypeAdapter
from wireup import injectable

from .....diagrams.contracts import RelativeSourcePath
from ....contracts.comparison import ArchitectureComparison
from ....contracts.correspondence import UnverifiedReason
from ....contracts.evidence import (
    ContentDigest,
    DeclarationCoordinate,
    EvidencePayloadSchema,
    EvidenceReference,
    FactFacet,
    FilesystemEntry,
    FilesystemEntryKind,
    FilesystemObservation,
    FilesystemScope,
    InventoryCompleteness,
    InventoryEvidence,
    KnownContentDigest,
    MemberCoordinate,
    ObservationIdentity,
    ObservationScope,
    ScopedCodeMapObservation,
    SourceEvidence,
    SourceEvidenceRecord,
    StructuralCoordinate,
)
from ....contracts.identity import ConformanceEngineRevision, ConformanceInputRevision, SourceCaptureRevision
from ....contracts.manifest import ArchitectureContractManifest
from ....errors import ProjectsError
from ...reports.adapters.architecture import ArchitectureAdapter
from ...reports.model import ArchitectureSource


@injectable
@dataclass(frozen=True)
class ArchitectureEvidenceService:
    architecture: ArchitectureAdapter

    def digest(self, payload: JsonValue) -> str:
        return sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
        ).hexdigest()

    def observe(self, source: ArchitectureSource, manifest: ArchitectureContractManifest) -> SourceEvidence:
        scopes = {scope for unit in manifest.units for scope in unit.correspondence.scopes}
        captures: list[ScopedCodeMapObservation] = []
        for scope in sorted(scopes, key=lambda item: item.model_dump_json()):
            observed = self.architecture.observe_scope(source, scope, ())
            code_map = self.architecture.code_map(source, observed)
            if self.architecture.observe_scope(source, scope, ()).source_digest != observed.source_digest:
                raise ProjectsError("Source inventory changed while Modwire captured conformance evidence.")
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
        filesystem = self.inventory(manifest, tuple(captures))
        revisions = tuple(capture.revision for capture in captures)
        model_revision = manifest.units[0].authoring.model.revision
        configuration_digest = self.digest(sorted({unit.correspondence.digest for unit in manifest.units}))
        inputs = ConformanceInputRevision(
            manifest_digest=manifest.digest,
            model_revision=model_revision,
            configuration_digest=configuration_digest,
            filesystem_digest=filesystem.digest,
            captures=revisions,
            engine_revision=ConformanceEngineRevision.UNIVERSAL_V1,
            digest=self.digest(
                {
                    "manifest_digest": manifest.digest,
                    "model_revision": model_revision,
                    "configuration_digest": configuration_digest,
                    "filesystem_digest": filesystem.digest,
                    "captures": [revision.model_dump_json() for revision in revisions],
                    "engine_revision": ConformanceEngineRevision.UNIVERSAL_V1,
                }
            ),
        )
        return SourceEvidence(inputs=inputs, filesystem=filesystem, captures=tuple(captures))

    def inventory(
        self,
        manifest: ArchitectureContractManifest,
        captures: tuple[ScopedCodeMapObservation, ...],
    ) -> FilesystemObservation:
        entries: dict[RelativeSourcePath, FilesystemEntry] = {}
        for capture in captures:
            for entry in capture.observation.entries:
                path = capture.scope.root.join(RelativeSourcePath(entry.relative_path))
                observed = FilesystemEntry(
                    path=path,
                    kind=FilesystemEntryKind.REGULAR_FILE,
                    content_digest=ContentDigest(KnownContentDigest(value=entry.content_digest)),
                )
                if path in entries and entries[path] != observed:
                    raise ProjectsError("Modwire captures disagree about the content of a shared source file.")
                entries[path] = observed
        ordered = tuple(sorted(entries.values(), key=lambda entry: entry.path.root))
        inventories = tuple(
            InventoryEvidence(
                root=unit.source_root,
                coordinate=StructuralCoordinate(
                    scope=ObservationScope(FilesystemScope()),
                    path=unit.source_root,
                    owners=(),
                    member=MemberCoordinate(DeclarationCoordinate()),
                    facet=FactFacet.FILE,
                ),
                exclusions=unit.exclusions,
                completeness=InventoryCompleteness.INCOMPLETE,
                reasons=(UnverifiedReason.INCOMPLETE_INVENTORY,),
            )
            for unit in manifest.units
        )
        return FilesystemObservation(
            digest=self.digest(
                {
                    "entries": [entry.model_dump_json() for entry in ordered],
                    "inventories": [inventory.model_dump_json() for inventory in inventories],
                }
            ),
            entries=ordered,
            inventories=inventories,
        )

    def records(self, evidence: SourceEvidence, comparison: ArchitectureComparison) -> tuple[SourceEvidenceRecord, ...]:
        references = {reference for receipt in comparison.receipts for reference in receipt.provenance.source_evidence}
        for document in comparison.findings:
            references.update(document.root.provenance.source_evidence)
        payloads: dict[tuple[str, ObservationIdentity], tuple[EvidencePayloadSchema, BaseModel]] = {
            (evidence.filesystem.digest, ObservationIdentity(entry.path)): (
                EvidencePayloadSchema.FILESYSTEM_ENTRY_V1,
                entry,
            )
            for entry in evidence.filesystem.entries
        }
        for capture in evidence.captures:
            for file in capture.code_map.code_map.extraction.files.values():
                payloads.update(
                    (
                        (capture.revision.digest, ObservationIdentity(item.declaration_id)),
                        (EvidencePayloadSchema.MODWIRE_SOURCE_FACT_V14, item),
                    )
                    for item in (
                        *file.declarations,
                        *file.canonical_callables(),
                        *file.values,
                        *file.namespaces,
                        *file.callable_aliases,
                        *(prop for owner in file.declarations for prop in owner.properties),
                        *(signature for owner in file.declarations for signature in owner.signatures),
                    )
                )
        return tuple(
            SourceEvidenceRecord(
                reference=reference,
                producer_schema=payloads[(reference.capture_digest, reference.observation)][0],
                payload=TypeAdapter(dict[str, JsonValue]).validate_json(
                    payloads[(reference.capture_digest, reference.observation)][1].model_dump_json()
                ),
            )
            for reference in sorted(references, key=EvidenceReference.model_dump_json)
        )
