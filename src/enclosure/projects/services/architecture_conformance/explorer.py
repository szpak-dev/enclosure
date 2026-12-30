from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.architecture import ArchitectureContractUnitContract
from ....shared.contracts.assertions import ArchitectureAssertionKind
from ....shared.contracts.evidence import ObservationScopeKind
from ....shared.contracts.explorer import (
    AcceptedCoverageView,
    AcceptedDiagramView,
    ExplorerAssertion,
    ExplorerTypeName,
    ProjectConformanceOutline,
)
from ....shared.contracts.operating import OperatingContractBindingState
from ...errors import ProjectsError
from ..adapter.outbound.diagram_structure_adapter import DiagramStructureAdapter
from ..architecture_contracts.service import ArchitectureContractsService
from ..architecture_manifests.service import ArchitectureManifestService
from ..contracts.service import OperatingContractsService


@injectable
@dataclass(frozen=True)
class ConformanceExplorer:
    contracts: OperatingContractsService
    manifests: ArchitectureManifestService
    publications: ArchitectureContractsService
    diagrams: DiagramStructureAdapter

    def _accepted_unit(self, project_id: str, publication_id: str, unit_key: str) -> ArchitectureContractUnitContract:
        for unit in self.publications.get(project_id, publication_id).units:
            if unit.key == unit_key:
                return unit
        raise ProjectsError("The requested unit does not belong to this publication.")

    def coverage_view(self, project_id: str, publication_id: str, unit_key: str) -> AcceptedCoverageView:
        inventory = self.publications.get(project_id, publication_id).inventory
        for root in inventory.roots:
            if root.key == unit_key:
                return AcceptedCoverageView(
                    source_root=root.source_root,
                    coverage=inventory.coverage,
                    exclusions=tuple(item for item in inventory.exclusions if item.path.is_within(root.source_root)),
                    excluded_directories=inventory.excluded_directories,
                    file_only=tuple(item for item in inventory.file_only if item.path.is_within(root.source_root)),
                )
        raise ProjectsError("The requested inventory root does not belong to this publication.")

    def diagram_view(self, project_id: str, publication_id: str, unit_key: str, diagram_id: str) -> AcceptedDiagramView:
        unit = self._accepted_unit(project_id, publication_id, unit_key)
        for diagram in unit.diagrams:
            if diagram.diagram_id == diagram_id:
                return AcceptedDiagramView(
                    diagram_id=diagram_id,
                    diagram_revision=diagram.diagram_revision,
                    diagram_kind=diagram.kind,
                    source=self.diagrams.archived_source(diagram),
                )
        raise ProjectsError("The requested diagram does not belong to this accepted unit.")

    def outline(self, project_id: str) -> ProjectConformanceOutline:
        binding = self.contracts.get_binding(project_id)
        manifest = (
            self.manifests.accepted(binding) if binding.state == OperatingContractBindingState.CONFIGURED else None
        )
        if manifest is None:
            return ProjectConformanceOutline(publication_id=None, manifest_digest=None, assertions=(), types=())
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
        return ProjectConformanceOutline(
            publication_id=manifest.publication_id,
            manifest_digest=manifest.digest,
            assertions=tuple(assertions),
            types=tuple(
                ExplorerTypeName(identity=item.identity, name=item.name)
                for item in manifest.units[0].authoring.model.types
            ),
        )
