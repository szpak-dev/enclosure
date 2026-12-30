import json
from dataclasses import dataclass
from hashlib import sha256

from django.db import transaction
from wireup import injectable

from ....shared.contracts.architecture import (
    ArchitectureContractCandidate,
    ArchitectureContractDiagramContract,
    ArchitectureContractPublication,
    ArchitectureContractUnitContract,
    ArchitectureContractUnitInput,
    ArchitectureInventory,
    ArchitecturePublicationContent,
    ArchitecturePublicationVersion,
)
from ....shared.contracts.assertions import ArchitectureAssertionKind
from ....shared.contracts.evidence import ObservationScopeKind
from ....shared.contracts.explorer import ExplorerAssertion, ExplorerTypeName, ProjectConformanceOutline
from ....shared.contracts.manifest import ArchitectureContractManifest
from ....shared.contracts.operating import OperatingContractReference
from ....shared.contracts.snapshot import DiagramContractSnapshot
from ....shared.contracts.universal import StructuralDiagramKind
from ...errors import ProjectsError
from ..adapter.outbound.diagram_structure_adapter import DiagramStructureAdapter
from ..architecture_manifests.compilation import ArchitectureManifestCompilation
from ..architecture_manifests.compiler import ArchitectureContractCompiler
from ..architecture_manifests.inventory import ArchitectureInventoryValidator
from .correspondence import CorrespondenceValidator
from .repository import ArchitectureContractRepository


@injectable
@dataclass(frozen=True)
class ArchitectureContractsService:
    diagrams: DiagramStructureAdapter
    compiler: ArchitectureContractCompiler
    compilation: ArchitectureManifestCompilation
    inventory_validator: ArchitectureInventoryValidator
    correspondence: CorrespondenceValidator
    repository: ArchitectureContractRepository

    def publish(
        self,
        project_id: str,
        inventory: ArchitectureInventory,
        units: tuple[ArchitectureContractUnitInput, ...],
    ) -> ArchitectureContractPublication:
        if not units:
            raise ProjectsError("An architecture contract requires at least one contract unit.")
        if len({unit.authoring.model.revision for unit in units}) != 1:
            raise ProjectsError("A publication must pin one universal model revision across its contract units.")
        unit_keys: set[str] = set()
        diagram_ids: set[str] = set()
        resolved_units: list[ArchitectureContractUnitContract] = []
        for unit in units:
            if unit.key in unit_keys:
                raise ProjectsError(f"Architecture contract unit key {unit.key!r} is duplicated.")
            unit_keys.add(unit.key)
            if self.diagrams.authoring_context(unit.diagram_set_id) != unit.authoring:
                raise ProjectsError("Publication authoring context is stale or does not belong to this set.")
            self.correspondence.validate(unit)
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
                )
            )

        authority = f"project:{project_id}:architecture-contract"
        content = ArchitecturePublicationContent(inventory=inventory, units=tuple(resolved_units))
        canonical = json.dumps(
            {
                "project_id": project_id,
                "authority": authority,
                **content.document(),
                "schema_version": ArchitecturePublicationVersion.UNIVERSAL_V2,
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
            inventory=content.inventory,
            units=content.units,
        )
        compiled = self.compiler.compile(candidate.units)
        self.inventory_validator.validate(inventory, compiled)
        with transaction.atomic():
            publication = self.repository.publish(candidate)
            self.store_outline(self.compilation.assemble(publication, compiled))
            return publication

    def outline(self, project_id: str, reference: OperatingContractReference) -> ProjectConformanceOutline:
        saved = self.repository.outline(project_id, reference)
        if saved:
            return ProjectConformanceOutline.model_validate_json(saved)
        publication = self.get(project_id, reference.id)
        return self.store_outline(self.compilation.compile(publication))

    def store_outline(self, manifest: ArchitectureContractManifest) -> ProjectConformanceOutline:
        assertions = []
        for unit in manifest.units:
            coordinates = unit.coordinates()
            languages = {scope.key: scope.language for scope in unit.correspondence.scopes}
            for document in unit.assertions:
                assertion = document.root
                coordinate = (
                    assertion.coordinate(assertion.file_scope(manifest.inventory))
                    if assertion.kind == ArchitectureAssertionKind.FILE
                    else coordinates[assertion.reference()]
                )
                scope = coordinate.scope.root
                assertions.append(
                    ExplorerAssertion(
                        assertion=document,
                        coordinate=coordinate,
                        language=languages[scope.scope_key]
                        if scope.kind == ObservationScopeKind.LANGUAGEOBSERVATIONSCOPE
                        else None,
                    )
                )
        outline = ProjectConformanceOutline(
            publication_id=manifest.publication_id,
            manifest_digest=manifest.digest,
            assertions=tuple(assertions),
            types=tuple(
                ExplorerTypeName(identity=item.identity, name=item.name)
                for item in manifest.units[0].authoring.model.types
            ),
        )
        self.repository.store_outline(manifest, outline)
        return outline

    def get(self, project_id: str, publication_id: str) -> ArchitectureContractPublication:
        return self.repository.get(project_id, publication_id)

    def current(self, project_id: str) -> ArchitectureContractPublication:
        return self.repository.current(project_id)
