import json
from dataclasses import dataclass
from hashlib import sha256

from pydantic import JsonValue
from wireup import injectable

from .....diagrams.contracts.structure.path import RelativeSourcePath
from ....errors import ProjectsError
from ...architecture_manifests.model import ArchitectureContractManifest
from ...reports.adapters.architecture import ArchitectureAdapter
from ...reports.model import ArchitectureSource
from ..correspondence.model import LanguageScope, UnverifiedReason
from .identity.model import ConformanceEngineRevision, ConformanceInputRevision, SourceCaptureRevision
from .model import (
    ContentDigest,
    DeclarationCoordinate,
    FactFacet,
    FilesystemEntry,
    FilesystemEntryKind,
    FilesystemObservation,
    FilesystemScope,
    InventoryCompleteness,
    InventoryEvidence,
    KnownContentDigest,
    MemberCoordinate,
    ObservationScope,
    ScopedCodeMapObservation,
    SourceEvidence,
    StructuralCoordinate,
)


@injectable
@dataclass(frozen=True)
class ArchitectureEvidenceService:
    architecture: ArchitectureAdapter

    def digest(self, payload: JsonValue) -> str:
        return sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
        ).hexdigest()

    def observe(self, source: ArchitectureSource, manifest: ArchitectureContractManifest) -> SourceEvidence:
        scopes: dict[LanguageScope, set[RelativeSourcePath]] = {}
        for unit in manifest.units:
            for scope in unit.correspondence.scopes:
                scopes.setdefault(scope, set()).update(unit.source_root.join(item.path) for item in unit.exclusions)
        captures: list[ScopedCodeMapObservation] = []
        for scope, exclusions in sorted(scopes.items(), key=lambda item: item[0].model_dump_json()):
            observed = self.architecture.observe_scope(
                source, scope, tuple(sorted(exclusions, key=lambda path: path.root))
            )
            code_map = self.architecture.code_map(source, observed)
            if (
                self.architecture.observe_scope(
                    source, scope, tuple(sorted(exclusions, key=lambda path: path.root))
                ).source_digest
                != observed.source_digest
            ):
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
