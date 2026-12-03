import json
from dataclasses import dataclass
from hashlib import sha256

from wireup import injectable

from ....diagrams.contracts.structure.path import RelativeSourcePath
from ....diagrams.services.contracts.model import DiagramContractSnapshot
from ...errors import ProjectsError
from ..adapters.diagrams import DiagramStructureAdapter
from ..architecture_manifests.compiler import ArchitectureContractCompiler
from .model import (
    ArchitectureClassPlacement,
    ArchitectureContractCandidate,
    ArchitectureContractDiagramContract,
    ArchitectureContractDiagramKind,
    ArchitectureContractExclusionContract,
    ArchitectureContractPublication,
    ArchitectureContractUnitContract,
    ArchitectureContractUnitInput,
)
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
            tree_members = tuple(
                member for member in unit.diagrams if member.kind == ArchitectureContractDiagramKind.TREE_VIEW
            )
            if not tree_members:
                raise ProjectsError(f"Architecture contract unit {unit.key!r} requires at least one TreeView.")
            if not any(member.kind == ArchitectureContractDiagramKind.CLASS_DIAGRAM for member in unit.diagrams):
                raise ProjectsError(f"Architecture contract unit {unit.key!r} requires a ClassDiagram.")

            exclusion_paths: set[RelativeSourcePath] = set()
            for exclusion in unit.exclusions:
                if exclusion.path in exclusion_paths:
                    raise ProjectsError(
                        f"Architecture exclusion {exclusion.path!r} is duplicated in unit {unit.key!r}."
                    )
                exclusion_paths.add(exclusion.path)

            resolved_diagrams: list[DiagramContractSnapshot] = []
            for member in unit.diagrams:
                if member.diagram_id in diagram_ids:
                    raise ProjectsError(f"Architecture diagram {member.diagram_id!r} is duplicated in the publication.")
                diagram_ids.add(member.diagram_id)
                resolved = self.diagrams.resolve(
                    unit.diagram_set_id,
                    member.diagram_id,
                    member.expected_revision,
                )
                if resolved.draft:
                    raise ProjectsError(f"Architecture diagram {member.diagram_id!r} is still a draft.")
                expected_kind = member.kind.value
                if resolved.kind != expected_kind:
                    raise ProjectsError(
                        f"Architecture diagram {member.diagram_id!r} has kind {resolved.kind!r}; "
                        f"contract kind requires {expected_kind!r}."
                    )
                resolved_diagrams.append(resolved)
            resolved_units.append(
                ArchitectureContractUnitContract(
                    key=unit.key,
                    diagram_set_id=unit.diagram_set_id,
                    source_root=unit.source_root,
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
                    placements=tuple(
                        ArchitectureClassPlacement(
                            class_diagram_id=placement.class_diagram_id,
                            class_element_id=placement.class_element_id,
                            tree_diagram_id=placement.tree_diagram_id,
                            file_element_id=placement.file_element_id,
                            scope_key=placement.scope_key,
                            source_owner=placement.source_owner,
                        )
                        for placement in unit.placements
                    ),
                    exclusions=tuple(
                        ArchitectureContractExclusionContract(path=exclusion.path, reason=exclusion.reason)
                        for exclusion in unit.exclusions
                    ),
                )
            )

        authority = f"project:{project_id}:architecture-contract"
        canonical = json.dumps(
            {
                "project_id": project_id,
                "authority": authority,
                "units": [unit.model_dump(mode="json") for unit in resolved_units],
                "schema_version": 3,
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
        self.compiler.compile(candidate.units)
        return self.repository.publish(candidate)

    def get(self, project_id: str, publication_id: str) -> ArchitectureContractPublication:
        return self.repository.get(project_id, publication_id)

    def current(self, project_id: str) -> ArchitectureContractPublication:
        return self.repository.current(project_id)
