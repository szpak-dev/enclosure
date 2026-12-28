from dataclasses import dataclass
from importlib.metadata import version

from django.conf import settings
from wireup import injectable

from .....shared.contracts.health_storage import HealthProducerPackage
from .....shared.contracts.operating import OperatingContractBindingState
from ....errors import HealthArtifactStale, ProjectsError
from ...architecture_conformance.correspondence.catalogue.runtime import ConformanceRuntimeIdentityService
from ...contracts.service import OperatingContractsService
from ...registry.service import RegistryService
from ...reports.adapters.architecture import ArchitectureAdapter
from ...workspaces.service import WorkspaceService
from ..graph import GuidanceGraphService
from .model import HealthArtifactInputs, HealthEvaluationInputs


@injectable
@dataclass(frozen=True)
class HealthFreshnessService:
    registry: RegistryService
    workspaces: WorkspaceService
    contracts: OperatingContractsService
    graphs: GuidanceGraphService
    architecture: ArchitectureAdapter
    runtime: ConformanceRuntimeIdentityService

    def capture(self, project_id: str, workspace_id: str) -> HealthEvaluationInputs:
        project = self.registry.get(project_id)
        workspace = self.workspaces.get(project_id, workspace_id)
        configuration = self.registry.get_current_architecture_configuration(project_id)
        binding = self.contracts.get_binding(project_id)
        if binding.state == OperatingContractBindingState.UNCONFIGURED:
            raise ProjectsError("Project health requires a configured operating contract.")
        return HealthEvaluationInputs(
            project=project,
            workspace=workspace,
            configuration=configuration,
            binding=binding,
            guidance=self.graphs.build(project_id, binding),
            runtime_version=settings.RELEASE_VERSION,
            producer_version=version(HealthProducerPackage.MODWIRE),
            conformance_runtime=self.runtime.capture(),
        )

    def assert_current(self, artifact: HealthArtifactInputs) -> None:
        inputs = artifact.evaluation
        if self.capture(inputs.project.id, inputs.workspace.id) != inputs:
            raise HealthArtifactStale("Project health inputs changed; run a new health check before reading pages.")
        source = inputs.source()
        report = self.architecture.observe_source(source)
        digests = {report.scan: report.source_digest}
        if report.source_digest != artifact.source_revision.report_digest:
            raise HealthArtifactStale("Project source changed; run a new health check before reading pages.")
        for observed in artifact.source_revision.scopes:
            scan = observed.scope.scan()
            if scan not in digests:
                digests[scan] = self.architecture.observe_scope(source, observed.scope).source_digest
            if digests[scan] != observed.source_digest:
                raise HealthArtifactStale("Conformance source changed; run a new health check before reading pages.")
        for observed in artifact.source_revision.filesystems:
            current = self.architecture.observe_files(source, observed.scope)
            if self.architecture.file_revision(observed.scope, current) != observed:
                raise HealthArtifactStale("Conformance files changed; run a new health check before reading pages.")
        if self.capture(inputs.project.id, inputs.workspace.id) != inputs:
            raise HealthArtifactStale("Project health inputs changed while validating the stored result.")
