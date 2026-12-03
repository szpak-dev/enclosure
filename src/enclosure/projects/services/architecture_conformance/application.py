from dataclasses import dataclass

from wireup import injectable

from ...errors import ProjectsError
from ..architecture_contracts.model import ArchitectureContractPublication, ArchitectureContractUnitInput
from ..architecture_contracts.service import ArchitectureContractsService
from ..architecture_manifests.model import ArchitectureContractManifest
from ..architecture_manifests.service import ArchitectureManifestService
from ..contracts.service import OperatingContractsService
from ..health.service import ProjectHealthService
from ..registry.service import RegistryService
from ..reports.architecture.model import ArchitectureFindingPage
from ..reports.architecture.service import ArchitectureHealthReportService
from ..reports.model import ProjectHealthReport
from ..workspaces.service import WorkspaceService


@injectable
@dataclass(frozen=True)
class ArchitectureConformanceApplicationService:
    registry: RegistryService
    architecture_contracts: ArchitectureContractsService
    architecture_manifests: ArchitectureManifestService
    contracts: OperatingContractsService
    workspaces: WorkspaceService
    health: ProjectHealthService
    architecture_health_reports: ArchitectureHealthReportService

    def publish_project_architecture_contract(
        self, project_id: str, units: tuple[ArchitectureContractUnitInput, ...]
    ) -> ArchitectureContractPublication:
        self.registry.get(project_id)
        return self.architecture_contracts.publish(project_id, units)

    def get_project_architecture_contract(
        self, project_id: str, publication_id: str
    ) -> ArchitectureContractPublication:
        self.registry.get(project_id)
        return self.architecture_contracts.get(project_id, publication_id)

    def compile_project_architecture_manifest(
        self, project_id: str, publication_id: str
    ) -> ArchitectureContractManifest:
        self.registry.get(project_id)
        return self.architecture_manifests.compile(project_id, publication_id)

    def check_health(self, project_id: str, workspace_id: str) -> ProjectHealthReport:
        project = self.registry.get(project_id)
        configuration = self.registry.get_current_architecture_configuration(project_id)
        binding = self.contracts.get_binding(project_id)
        if binding.state == "unconfigured":
            raise ProjectsError("Project health requires a configured operating contract.")
        workspace = self.workspaces.get(project_id, workspace_id)
        report = self.health.check(project, workspace, configuration, binding)
        if (
            self.registry.get_current_architecture_configuration(project_id) != configuration
            or self.contracts.get_binding(project_id) != binding
            or self.workspaces.get(project_id, workspace_id) != workspace
            or self.registry.get(project_id) != project
        ):
            raise ProjectsError("Project health inputs changed during evaluation.")
        return report

    def read_architecture_health_findings(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureFindingPage:
        return self.architecture_health_reports.read_findings(
            self.check_health(project_id, workspace_id), expected_revision, offset, limit
        )
