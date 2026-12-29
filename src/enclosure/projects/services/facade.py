from dataclasses import dataclass
from pathlib import Path

from django.db import transaction
from pydantic import JsonValue
from wireup import injectable

from ...security.services.actors import Actor
from ...shared.contracts.architecture import ArchitectureContractPublication
from ...shared.contracts.evidence import ArchitectureEvidencePage
from ...shared.contracts.explorer import (
    AcceptedCoverageView,
    AcceptedDiagramView,
    LatestWorkspaceCheck,
    ProjectConformanceOutline,
    WorkspaceConformanceResult,
)
from ...shared.contracts.guidance import GuidancePreview
from ...shared.contracts.health import HealthFindingKind, HealthFindingPage, ProjectHealthReport
from ...shared.contracts.manifest import ArchitectureContractManifest
from ...shared.contracts.reporting import ArchitectureFindingPage, ArchitectureOmissionPage, ArchitectureReceiptPage
from ..api import schemas
from ..errors import ProjectsError
from .adapters.scaffoldings import ScaffoldingsAdapter
from .architecture_conformance.application import ArchitectureConformanceApplicationService
from .architecture_conformance.explorer import ConformanceExplorer
from .context.model import WorkspaceContext
from .context.service import WorkspaceContextService
from .contracts.model import (
    ConfiguredOperatingContractBinding,
    OperatingContract,
    OperatingContractReference,
    OperatingContractRevision,
    OperatingContractUpdatePolicy,
    UnconfiguredOperatingContractBinding,
)
from .contracts.service import OperatingContractsService
from .generation import GenerationResult, GenerationService
from .health.graph import GuidanceGraphService
from .health.model import (
    GuidanceRelationship,
    GuidanceRelationshipInput,
    GuidanceRelationshipPage,
)
from .registry.model import (
    ArchitectureConfiguration,
    ArchitectureConfigurationContent,
    ArchitectureConfigurationDocument,
    ArchitectureConfigurationPage,
    Project,
    ProjectCandidate,
    ProjectPage,
)
from .registry.service import RegistryService
from .reports.adapters.architecture import ArchitectureAdapter
from .reports.model import ArchitectureSource, InsightContentPage, InsightPage, InsightReportSet, InsightsReport
from .reports.service import ReportsService
from .routing.model import GuidanceScope, GuidanceScopePage
from .routing.service import WorkspaceRoutingService
from .stack import DiscoveredProject, StackDetector
from .workspaces.model import (
    WorkspaceBinding,
    WorkspaceLocation,
    WorkspacePage,
    WorkspaceResolution,
    WorkspaceStatus,
)
from .workspaces.service import WorkspaceService


@injectable
@dataclass(frozen=True)
class ProjectsService:
    explorer: ConformanceExplorer
    architecture: ArchitectureAdapter
    architecture_conformance: ArchitectureConformanceApplicationService
    contracts: OperatingContractsService
    context: WorkspaceContextService
    generation: GenerationService
    graph: GuidanceGraphService
    scaffoldings: ScaffoldingsAdapter
    stack: StackDetector
    reports: ReportsService
    registry: RegistryService
    routing: WorkspaceRoutingService
    workspaces: WorkspaceService

    def discover_project(self, root: str) -> DiscoveredProject:
        stack = self.stack.detect(root)
        return DiscoveredProject(root=root, stack=stack)

    def find_all_projects(self) -> tuple[Project, ...]:
        return self.registry.find_all()

    def find_project_page(self, offset: int, limit: int) -> ProjectPage:
        return self.registry.find_page(offset, limit)

    def find_project_by_root(self, root: str) -> Project:
        return self.resolve_workspace(root).project

    def resolve_workspace(self, root: str) -> WorkspaceResolution:
        return self.workspaces.resolve(root)

    def get_project(self, project_id: str) -> Project:
        return self.registry.get(project_id)

    def find_project_architecture_configurations(
        self,
        project_id: str,
    ) -> tuple[ArchitectureConfiguration, ...]:
        return self.registry.find_architecture_configurations(project_id)

    def find_project_architecture_configuration_page(
        self,
        project_id: str,
        offset: int,
        limit: int,
    ) -> ArchitectureConfigurationPage:
        return self.registry.find_architecture_configuration_page(project_id, offset, limit)

    def get_project_architecture_configuration(
        self,
        project_id: str,
        configuration_id: str,
    ) -> ArchitectureConfiguration:
        return self.registry.get_architecture_configuration(project_id, configuration_id)

    def read_project_architecture_configuration_content(
        self,
        project_id: str,
        configuration_id: str,
        document: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> ArchitectureConfigurationContent:
        return self.registry.read_architecture_configuration_content(
            project_id,
            configuration_id,
            ArchitectureConfigurationDocument(document),
            expected_revision,
            offset,
            limit,
        )

    def publish_project_architecture_contract(
        self,
        project_id: str,
        input: schemas.PublishArchitectureContract,
    ) -> ArchitectureContractPublication:
        return self.architecture_conformance.publish_project_architecture_contract(
            project_id,
            input.inventory,
            input.units,
        )

    def get_project_architecture_contract(
        self, project_id: str, publication_id: str
    ) -> ArchitectureContractPublication:
        return self.architecture_conformance.get_project_architecture_contract(project_id, publication_id)

    def compile_project_architecture_manifest(
        self, project_id: str, publication_id: str
    ) -> ArchitectureContractManifest:
        return self.architecture_conformance.compile_project_architecture_manifest(project_id, publication_id)

    def find_workspaces(self, project_id: str) -> tuple[WorkspaceBinding, ...]:
        return self.workspaces.find(project_id)

    def find_workspace_page(self, project_id: str, offset: int, limit: int) -> WorkspacePage:
        return self.workspaces.find_page(project_id, offset, limit)

    def get_workspace(self, project_id: str, workspace_id: str) -> WorkspaceBinding:
        return self.workspaces.get(project_id, workspace_id)

    def bind_workspace(self, project_id: str, root: str, architecture_root: str) -> WorkspaceBinding:
        return self.workspaces.bind(
            project_id,
            WorkspaceLocation(root=root, architecture_root=architecture_root),
        )

    def replace_workspace(
        self,
        project_id: str,
        workspace_id: str,
        root: str,
        architecture_root: str,
        expected_revision: int,
    ) -> WorkspaceBinding:
        return self.workspaces.replace(
            project_id,
            workspace_id,
            WorkspaceLocation(root=root, architecture_root=architecture_root),
            expected_revision,
        )

    def inspect_workspace(self, project_id: str, workspace_id: str) -> WorkspaceStatus:
        return self.workspaces.inspect(project_id, workspace_id)

    def delete_workspace(self, project_id: str, workspace_id: str, expected_revision: int) -> None:
        self.workspaces.delete(project_id, workspace_id, expected_revision)

    def get_workspace_context(self, root: str, task: str) -> WorkspaceContext:
        resolution = self.resolve_workspace(root)
        return self.context.resolve(
            resolution.project.id,
            resolution.workspace.root,
            self.contracts.get_binding(resolution.project.id),
            task,
        )

    def find_guidance_scopes(self, project_id: str) -> tuple[GuidanceScope, ...]:
        self.registry.get(project_id)
        return self.routing.find_scopes(project_id)

    def find_guidance_scope_page(self, project_id: str, offset: int, limit: int) -> GuidanceScopePage:
        self.registry.get(project_id)
        return self.routing.find_scope_page(project_id, offset, limit)

    def replace_guidance_scopes(
        self,
        project_id: str,
        record_ids: tuple[str, ...],
    ) -> tuple[GuidanceScope, ...]:
        self.registry.get(project_id)
        return self.routing.replace_scopes(project_id, record_ids)

    def find_guidance_relationships(self, project_id: str) -> tuple[GuidanceRelationship, ...]:
        self.registry.get(project_id)
        return self.graph.find_relationships(project_id)

    def find_guidance_relationship_page(
        self,
        project_id: str,
        offset: int,
        limit: int,
    ) -> GuidanceRelationshipPage:
        self.registry.get(project_id)
        return self.graph.find_relationship_page(project_id, offset, limit)

    def replace_guidance_relationships(
        self,
        project_id: str,
        input: schemas.ReplaceGuidanceRelationships,
    ) -> tuple[GuidanceRelationship, ...]:
        self.registry.get(project_id)
        return self.graph.replace_relationships(
            project_id,
            tuple(
                GuidanceRelationshipInput(
                    source_record_id=relationship.source_record_id,
                    target_record_id=relationship.target_record_id,
                    kind=relationship.kind,
                )
                for relationship in input.relationships
            ),
        )

    def create_operating_contract(self, title: str, authority: str, provenance: str) -> OperatingContract:
        return self.contracts.create(title, authority, provenance)

    def get_operating_contract(self, contract_id: str) -> OperatingContract:
        return self.contracts.get(contract_id)

    @transaction.atomic
    def preview_operating_contract_revision(
        self,
        contract_id: str,
        input: schemas.PublishOperatingContractRevision,
        actor: Actor,
    ) -> GuidancePreview:
        record_ids = tuple(input.record_ids)
        impact = self.contracts.impact.publication(contract_id, record_ids)
        change = self.contracts.publication_change(
            contract_id,
            record_ids,
            tuple(OperatingContractReference.model_validate(item, from_attributes=True) for item in input.references),
        )
        return self.contracts.impact.preview(actor, change, impact)

    def publish_operating_contract_revision(
        self,
        contract_id: str,
        input: schemas.PublishOperatingContractRevision,
        actor: Actor,
        receipt: str,
    ) -> OperatingContractRevision:
        return self.contracts.publish(
            contract_id,
            tuple(input.record_ids),
            tuple(OperatingContractReference.model_validate(item, from_attributes=True) for item in input.references),
            actor,
            receipt,
        )

    @transaction.atomic
    def preview_operating_contract_binding(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        update_policy: str,
        actor: Actor,
    ) -> GuidancePreview:
        self.registry.get(project_id)
        impact = self.contracts.impact.binding(project_id, contract_id)
        change = self.contracts.binding_change(
            project_id,
            contract_id,
            version,
            OperatingContractUpdatePolicy(update_policy),
        )
        return self.contracts.impact.preview(actor, change, impact)

    def get_operating_contract_revision(self, contract_id: str, version: int) -> OperatingContractRevision:
        return self.contracts.get_revision(contract_id, version)

    def bind_project_operating_contract(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        update_policy: str,
        actor: Actor,
        receipt: str,
    ) -> ConfiguredOperatingContractBinding:
        self.registry.get(project_id)
        return self.contracts.bind(
            project_id,
            contract_id,
            version,
            OperatingContractUpdatePolicy(update_policy),
            actor,
            receipt,
        )

    def replace_project_operating_contract_binding(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        update_policy: str,
        actor: Actor,
        receipt: str,
    ) -> ConfiguredOperatingContractBinding:
        self.registry.get(project_id)
        return self.contracts.replace_binding(
            project_id,
            contract_id,
            version,
            OperatingContractUpdatePolicy(update_policy),
            actor,
            receipt,
        )

    def get_project_operating_contract_binding(
        self,
        project_id: str,
    ) -> ConfiguredOperatingContractBinding | UnconfiguredOperatingContractBinding:
        self.registry.get(project_id)
        return self.contracts.get_binding(project_id)

    def generate_source(
        self,
        project_id: str,
        workspace_id: str,
        destination: str,
        parameters: dict[str, JsonValue],
    ) -> GenerationResult:
        return self.generation.generate(
            self.registry.get(project_id),
            self.workspaces.get(project_id, workspace_id),
            destination,
            parameters,
        )

    def install_workspace_agent_instructions(
        self,
        project_id: str,
        workspace_id: str,
    ) -> GenerationResult:
        return self.generation.install_agent_instructions(self.workspaces.get(project_id, workspace_id))

    @transaction.atomic
    def register_project(
        self,
        input: schemas.RegisterProject,
    ) -> WorkspaceResolution:
        self._validate_project(input.boundaries_yaml, input.shape_yaml, input.scaffolding_id)
        contract_references = self.contracts.prepare_bootstrap(tuple(input.record_ids))
        workspace_location = self.workspaces.inspection.normalize(input.discovery.root, input.architecture_root)
        project = self.registry.register(
            ProjectCandidate(
                title=self._project_title(input.discovery.root),
                language_id=input.discovery.stack.language,
                language_version=input.discovery.stack.language_version,
                package_manager_id=input.discovery.stack.package_manager,
                scaffolding_id=input.scaffolding_id,
            ),
            input.boundaries_yaml,
            input.shape_yaml,
        )
        workspace = self.workspaces.bind(
            project.id,
            workspace_location,
        )
        self.contracts.bootstrap(project.id, contract_references)
        return WorkspaceResolution(project=project, workspace=workspace)

    def update_project(
        self,
        project_id: str,
        input: schemas.UpdateProject,
    ) -> Project:
        normalized_title = self._validate_title(input.title)
        self._validate_project(input.boundaries_yaml, input.shape_yaml, input.scaffolding_id)
        return self.registry.update(
            project_id,
            ProjectCandidate(
                title=normalized_title,
                language_id=input.stack.language,
                language_version=input.stack.language_version,
                package_manager_id=input.stack.package_manager,
                scaffolding_id=input.scaffolding_id,
            ),
            input.boundaries_yaml,
            input.shape_yaml,
        )

    def accepted_diagram(
        self, project_id: str, publication_id: str, unit_key: str, diagram_id: str
    ) -> AcceptedDiagramView:
        return self.explorer.diagram_view(project_id, publication_id, unit_key, diagram_id)

    def accepted_coverage(self, project_id: str, publication_id: str, unit_key: str) -> AcceptedCoverageView:
        return self.explorer.coverage_view(project_id, publication_id, unit_key)

    def conformance_outline(self, project_id: str) -> ProjectConformanceOutline:
        self.registry.get(project_id)
        return self.explorer.outline(project_id)

    def workspace_conformance(self, project_id: str, workspace_id: str) -> WorkspaceConformanceResult:
        return self.architecture_conformance.workspace_conformance(project_id, workspace_id)

    def latest_workspace_check(self, project_id: str, workspace_id: str) -> LatestWorkspaceCheck:
        self.workspaces.get(project_id, workspace_id)
        return LatestWorkspaceCheck(completed=self.architecture_conformance.checks.latest(project_id, workspace_id))

    def check_health(self, project_id: str, workspace_id: str) -> ProjectHealthReport:
        return self.architecture_conformance.check_health(project_id, workspace_id)

    def read_architecture_health_findings(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureFindingPage:
        return self.architecture_conformance.read_architecture_health_findings(
            project_id, workspace_id, expected_revision, offset, limit
        )

    def read_health_findings(
        self,
        project_id: str,
        workspace_id: str,
        kind: HealthFindingKind,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> HealthFindingPage:
        return self.architecture_conformance.read_health_findings(
            project_id,
            workspace_id,
            kind,
            expected_revision,
            offset,
            limit,
        )

    def read_insights(self, project_id: str, workspace_id: str) -> InsightsReport:
        return self.reports.summarize_insights_report(self._generate_insights_report(project_id, workspace_id))

    def _generate_insights_report(self, project_id: str, workspace_id: str) -> InsightReportSet:
        configuration = self.registry.get_current_architecture_configuration(project_id)
        project = self.registry.get(project_id)
        workspace = self.workspaces.get(project_id, workspace_id)
        return self.reports.generate_insights_report(
            ArchitectureSource(
                project_id=project_id,
                workspace_id=workspace_id,
                architecture_root=workspace.architecture_root,
                report_language=project.language_id,
                boundaries_yaml=configuration.boundaries_yaml,
                shape_yaml=configuration.shape_yaml,
            )
        )

    def read_insight_page(
        self,
        project_id: str,
        workspace_id: str,
        path: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> InsightPage:
        return self.reports.read_insight_page(
            self._generate_insights_report(project_id, workspace_id),
            path,
            expected_revision,
            offset,
            limit,
        )

    def read_insight_content(
        self,
        project_id: str,
        workspace_id: str,
        expected_revision: str,
        section_offset: int,
        item_offset: int,
        limit: int,
    ) -> InsightContentPage:
        return self.reports.read_insight_content(
            self._generate_insights_report(project_id, workspace_id),
            expected_revision,
            section_offset,
            item_offset,
            limit,
        )

    def _validate_project(
        self,
        boundaries_yaml: str,
        shape_yaml: str,
        scaffolding_id: str,
    ) -> None:
        self.scaffoldings.check_scaffolding_existence(scaffolding_id)
        self.architecture.validate_yaml_config(boundaries_yaml, shape_yaml)

    def _project_title(self, root: str) -> str:
        return self._validate_title(Path(root).expanduser().resolve().name)

    def _validate_title(self, title: str) -> str:
        normalized = title.strip()
        if not normalized:
            raise ProjectsError("Project title is required.")
        if len(normalized) > 255:
            raise ProjectsError("Project title must not exceed 255 characters.")
        return normalized

    def read_architecture_health_receipts(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureReceiptPage:
        return self.architecture_conformance.read_architecture_health_receipts(
            project_id, workspace_id, expected_revision, offset, limit
        )

    def read_architecture_health_evidence(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureEvidencePage:
        return self.architecture_conformance.read_architecture_health_evidence(
            project_id, workspace_id, expected_revision, offset, limit
        )

    def read_architecture_health_omissions(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureOmissionPage:
        return self.architecture_conformance.read_architecture_health_omissions(
            project_id, workspace_id, expected_revision, offset, limit
        )
