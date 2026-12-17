from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.architecture import ArchitectureContractUnitContract
from ....shared.contracts.assertions import ArchitectureAssertionKind
from ....shared.contracts.comparison import ArchitectureFindingKind, AssertionStatus
from ....shared.contracts.evidence import ObservationScopeKind
from ....shared.contracts.explorer import (
    AcceptedCoverageView,
    AcceptedDiagramView,
    ExplorerAssertion,
    ExplorerFinding,
    ExplorerTypeName,
    ProjectConformanceOutline,
    WorkspaceConformanceResult,
)
from ....shared.contracts.health import ProjectHealthReport
from ....shared.contracts.operating import OperatingContractBindingState
from ...errors import ProjectsError
from ..adapters.diagrams import DiagramStructureAdapter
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
        unit = self._accepted_unit(project_id, publication_id, unit_key)
        return AcceptedCoverageView(source_root=unit.source_root, coverage=unit.coverage, exclusions=unit.exclusions)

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
                if document.root.kind == ArchitectureAssertionKind.COVERAGE:
                    continue
                coordinate = coordinates[document.root.reference()]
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

    def result(self, report: ProjectHealthReport) -> WorkspaceConformanceResult:
        comparison = report.comparison
        return WorkspaceConformanceResult(
            revision=report.revision,
            manifest_digest=comparison.inputs.manifest_digest,
            notices=tuple(
                ExplorerFinding(
                    assertion_reference=item.assertion_reference,
                    coordinate=item.coordinate,
                    kind=item.kind,
                    reason=item.reason if item.kind == ArchitectureFindingKind.UNVERIFIED else None,
                    detail=item.detail if item.kind == ArchitectureFindingKind.UNVERIFIED else None,
                    differences=tuple(difference.root for difference in item.differences)
                    if item.kind == ArchitectureFindingKind.MISMATCHED
                    else (),
                )
                for item in (document.root for document in comparison.findings)
            ),
            verified=tuple(
                dict.fromkeys(
                    receipt.assertion_reference
                    for receipt in comparison.receipts
                    if receipt.status == AssertionStatus.VERIFIED
                )
            ),
            omissions=comparison.scope.omitted_assertions,
        )
