import json
from dataclasses import dataclass
from hashlib import sha256
from itertools import pairwise
from pathlib import PurePosixPath

from pydantic import JsonValue, TypeAdapter
from wireup import injectable

from ....shared.contracts.architecture import (
    ArchitectureContractCandidate,
    ArchitectureContractDiagramContract,
    ArchitectureContractPublication,
    ArchitectureContractUnitContract,
    ArchitectureContractUnitInput,
    ArchitecturePublicationVersion,
)
from ....shared.contracts.assertions import ArchitectureAssertionKind
from ....shared.contracts.path import RelativeSourcePath
from ....shared.contracts.snapshot import DiagramContractSnapshot
from ....shared.contracts.universal import StructuralDiagramKind
from ...errors import ProjectsError
from ..adapters.diagrams import DiagramStructureAdapter
from ..architecture_manifests.compiler import ArchitectureContractCompiler
from .repository import ArchitectureContractRepository


@injectable
@dataclass(frozen=True)
class ArchitectureContractsService:
    diagrams: DiagramStructureAdapter
    compiler: ArchitectureContractCompiler
    repository: ArchitectureContractRepository

    def publish(
        self,
        project_id: str,
        units: tuple[ArchitectureContractUnitInput, ...],
    ) -> ArchitectureContractPublication:
        if not units:
            raise ProjectsError("An architecture contract requires at least one contract unit.")
        if len({unit.authoring.model.revision for unit in units}) != 1:
            raise ProjectsError("A publication must pin one universal model revision across its contract units.")
        scopes = {scope.key: scope for unit in units for scope in unit.correspondence.scopes}
        if any(scopes[scope.key] != scope for unit in units for scope in unit.correspondence.scopes):
            raise ProjectsError("A language scope key must identify the same scope throughout a publication.")

        unit_keys: set[str] = set()
        diagram_ids: set[str] = set()
        resolved_units: list[ArchitectureContractUnitContract] = []
        for unit in units:
            if unit.key in unit_keys:
                raise ProjectsError(f"Architecture contract unit key {unit.key!r} is duplicated.")
            unit_keys.add(unit.key)
            if self.diagrams.diagrams.get_authoring_context(unit.diagram_set_id) != unit.authoring:
                raise ProjectsError("Publication authoring context is stale or does not belong to this set.")
            if unit.correspondence.model_revision != unit.authoring.model.revision:
                raise ProjectsError("Correspondence and authoring must pin the same universal model.")
            for binding in unit.correspondence.nominal_bindings:
                unit.authoring.model.resolve(binding.universal_identity)
            exclusion_paths: set[RelativeSourcePath] = set()
            for exclusion in unit.exclusions:
                if exclusion.path in exclusion_paths:
                    raise ProjectsError(
                        f"Architecture exclusion {exclusion.path!r} is duplicated in unit {unit.key!r}."
                    )
                exclusion_paths.add(exclusion.path)

            resolved_diagrams: list[DiagramContractSnapshot] = []
            kinds: set[StructuralDiagramKind] = set()
            for member in unit.diagrams:
                if member.diagram_id in diagram_ids:
                    raise ProjectsError(f"Unit {unit.key!r} repeats diagram {member.diagram_id!r} in the publication.")
                diagram_ids.add(member.diagram_id)
                try:
                    resolved = self.diagrams.resolve(unit.diagram_set_id, member.diagram_id, member.expected_revision)
                except ProjectsError as error:
                    raise ProjectsError(f"Could not publish unit {unit.key!r}. {error}") from error
                if resolved.draft:
                    raise ProjectsError(
                        f"Architecture diagram {member.diagram_id!r} in unit {unit.key!r} is still a draft."
                    )
                expected_kind = member.kind.value
                if resolved.kind != expected_kind:
                    raise ProjectsError(
                        f"Diagram {member.diagram_id!r} in unit {unit.key!r} has kind {resolved.kind!r} "
                        f"but the contract requires {expected_kind!r}."
                    )
                resolved_diagrams.append(resolved)
                kinds.add(member.kind)
            if StructuralDiagramKind.TREE_VIEW not in kinds:
                raise ProjectsError(f"Architecture contract unit {unit.key!r} requires at least one TreeView.")
            if StructuralDiagramKind.CLASS_DIAGRAM not in kinds:
                raise ProjectsError(f"Architecture contract unit {unit.key!r} requires a ClassDiagram.")
            resolved_units.append(
                ArchitectureContractUnitContract(
                    key=unit.key,
                    diagram_set_id=unit.diagram_set_id,
                    source_root=unit.source_root,
                    file_scan_policy=unit.file_scan_policy,
                    coverage=unit.coverage,
                    correspondence=unit.correspondence,
                    authoring=unit.authoring,
                    omitted_facets=unit.omitted_facets,
                    diagrams=tuple(
                        ArchitectureContractDiagramContract(
                            diagram_id=resolved.diagram_id,
                            diagram_revision=resolved.revision,
                            kind=member.kind,
                            snapshot_version=resolved.snapshot_version,
                            registry_fingerprint=resolved.registry_fingerprint,
                            snapshot_digest=resolved.snapshot_digest,
                            snapshot=resolved.snapshot,
                        )
                        for member, resolved in zip(unit.diagrams, resolved_diagrams, strict=True)
                    ),
                    placements=unit.placements,
                    exclusions=unit.exclusions,
                )
            )

        authority = f"project:{project_id}:architecture-contract"
        canonical = json.dumps(
            {
                "project_id": project_id,
                "authority": authority,
                "units": [
                    TypeAdapter(dict[str, JsonValue]).validate_json(unit.model_dump_json()) for unit in resolved_units
                ],
                "schema_version": ArchitecturePublicationVersion.UNIVERSAL_V1,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        revision = sha256(canonical.encode("utf-8")).hexdigest()
        candidate = ArchitectureContractCandidate(
            project_id=project_id,
            authority=authority,
            revision=revision,
            units=tuple(resolved_units),
        )
        for compiled in self.compiler.compile(candidate.units):
            files = sorted(
                (item.root for item in compiled.assertions if item.root.kind == ArchitectureAssertionKind.FILE),
                key=lambda file: PurePosixPath(file.path.root),
            )
            for parent, child in pairwise(files):
                if child.path.is_within(parent.path):
                    raise ProjectsError(
                        f"Unit {compiled.key!r} has conflicting file declarations. "
                        f"TreeView {parent.diagram_id!r} element {parent.element_id!r} declares {parent.path.root!r} "
                        f"and TreeView {child.diagram_id!r} element {child.element_id!r} declares {child.path.root!r}."
                    )
        return self.repository.publish(candidate)

    def get(self, project_id: str, publication_id: str) -> ArchitectureContractPublication:
        return self.repository.get(project_id, publication_id)

    def current(self, project_id: str) -> ArchitectureContractPublication:
        return self.repository.current(project_id)
