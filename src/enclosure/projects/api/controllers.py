from typing import Annotated

from django.http import HttpRequest
from modwire_hex.django import DjangoRequest
from ninja import Path, Query, Status
from ninja_extra import ControllerBase, api_controller, http_get, route
from sirenity import (
    SirenContinuation,
    SirenFollowUp,
    SirenItemFollowUp,
    SirenScope,
    SirenSourceInput,
    siren_follow_ups,
    siren_pagination,
)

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
from ...shared.contracts.health import HealthFindingPage, ProjectHealthReport
from ...shared.contracts.manifest import ArchitectureContractManifest
from ...shared.contracts.operating import OperatingContractBindingState
from ...shared.contracts.reporting import ArchitectureFindingPage, ArchitectureOmissionPage, ArchitectureReceiptPage
from ...shared.http.authentication import RequestIdentity
from ...shared.http.permissions import ReadSecurityPermission, SecurityPermission
from ..services.facade import (
    DetectedStack,
    DiscoveredProject,
    GuidanceRelationshipInput,
    ProjectOperation,
    ProjectsService,
)
from . import schemas


@api_controller("/projects", tags=["Projects"], permissions=[SecurityPermission])
class ProjectsController(ControllerBase):
    @route.post(
        "/{project_id}/architecture-contract-publications",
        response={201: ArchitectureContractPublication},
        operation_id="publish_project_architecture_contract",
        summary="Publish a project architecture contract",
        description="Validate exact diagram revisions and publish one immutable project architecture contract.",
    )
    def publish_architecture_contract(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.PublishArchitectureContract,
    ):
        publication = DjangoRequest.resolve(request, ProjectsService).publish_project_architecture_contract(
            project_id,
            body.inventory,
            body.units,
        )
        return Status(201, publication)

    @route.get(
        "/{project_id}/architecture-contract-publications/{publication_id}",
        response=ArchitectureContractPublication,
        operation_id="get_project_architecture_contract",
        summary="Get a project architecture contract",
        description="Return one immutable project architecture contract publication and its accepted evidence.",
    )
    def get_architecture_contract(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        publication_id: Annotated[str, Path(description="Architecture-contract publication identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).get_project_architecture_contract(
            project_id,
            publication_id,
        )

    @route.get(
        "/{project_id}/architecture-contract-publications/{publication_id}/manifest",
        response=ArchitectureContractManifest,
        operation_id="compile_project_architecture_manifest",
        summary="Compile a project architecture manifest",
        description="Compile accepted diagram evidence into one canonical expected-code contract.",
    )
    def compile_architecture_manifest(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        publication_id: Annotated[str, Path(description="Architecture-contract publication identifier.")],
    ):
        manifest = DjangoRequest.resolve(request, ProjectsService).compile_project_architecture_manifest(
            project_id,
            publication_id,
        )
        return manifest

    @route.post(
        "/operating-contracts",
        response={201: schemas.OperatingContract},
        operation_id="create_operating_contract",
        summary="Create an operating contract",
        description="Create an operating-contract envelope with one canonical authority and provenance.",
    )
    def create_operating_contract(self, request, body: schemas.CreateOperatingContract):
        contract = DjangoRequest.resolve(request, ProjectsService).create_operating_contract(
            body.title,
            body.authority,
            body.provenance,
        )
        return Status(201, contract)

    @route.get(
        "/operating-contracts/{contract_id}",
        response=schemas.OperatingContract,
        operation_id=ProjectOperation.READ_CONTRACT.value,
        summary="Get an operating contract",
        description="Return an operating-contract envelope and its canonical authority.",
    )
    def get_operating_contract(
        self,
        request,
        contract_id: Annotated[str, Path(description="Operating-contract identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).get_operating_contract(contract_id)

    @route.post(
        "/operating-contracts/{contract_id}/revision-preview",
        response=GuidancePreview,
        operation_id="preview_operating_contract_revision",
        summary="Preview contract publication",
        description="Review the exact guidance references, projects, revisions and follow-latest propagation.",
    )
    def preview_publication(
        self,
        request: HttpRequest,
        contract_id: Annotated[str, Path(description="Operating contract.")],
        body: schemas.PublishOperatingContractRevision,
    ) -> GuidancePreview:
        return DjangoRequest.resolve(request, ProjectsService).preview_operating_contract_revision(
            contract_id,
            tuple(body.record_ids),
            tuple(body.references),
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
        )

    @route.post(
        "/{project_id}/operating-contract-binding-preview",
        response=GuidancePreview,
        operation_id="preview_operating_contract_binding",
        summary="Preview a project binding",
        description="Review both sides of a binding change before creating or replacing it.",
    )
    def preview_binding(
        self,
        request: HttpRequest,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.WriteOperatingContractBinding,
    ) -> GuidancePreview:
        return DjangoRequest.resolve(request, ProjectsService).preview_operating_contract_binding(
            project_id,
            body.contract_id,
            body.version,
            body.update_policy,
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
        )

    @route.post(
        "/operating-contracts/{contract_id}/revisions",
        response={201: schemas.OperatingContractRevision},
        operation_id="publish_operating_contract_revision",
        summary="Publish an operating-contract revision",
        description="Validate and publish the next immutable revision of an operating contract.",
    )
    def publish_operating_contract_revision(
        self,
        request,
        contract_id: Annotated[str, Path(description="Operating-contract identifier.")],
        body: schemas.ReviewedPublication,
    ):
        revision = DjangoRequest.resolve(request, ProjectsService).publish_operating_contract_revision(
            contract_id,
            tuple(body.record_ids),
            tuple(body.references),
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
            body.receipt,
        )
        return Status(201, revision)

    @route.get(
        "/operating-contracts/{contract_id}/revisions/{version}",
        response=schemas.OperatingContractRevision,
        operation_id="get_operating_contract_revision",
        summary="Get an operating-contract revision",
        description="Return one immutable published operating-contract revision.",
    )
    def get_operating_contract_revision(
        self,
        request,
        contract_id: Annotated[str, Path(description="Operating-contract identifier.")],
        version: Annotated[int, Path(description="Contract-local revision number.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).get_operating_contract_revision(contract_id, version)

    @route.post(
        "/workspace-contexts",
        permissions=[ReadSecurityPermission],
        response=schemas.WorkspaceContext,
        operation_id="get_workspace_context",
        summary="Get workspace context",
        description="Resolve a registered workspace and return compact task-relevant linked guidance.",
    )
    def workspace_context(self, request, body: schemas.GetWorkspaceContext):
        return DjangoRequest.resolve(request, ProjectsService).get_workspace_context(body.root, body.task)

    @siren_pagination(
        http_get,
        "/{project_id}/guidance-scopes",
        response=schemas.GuidanceScopePage,
        operation_id="find_guidance_scopes",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
        item_follow_ups={
            "record": SirenItemFollowUp(
                operation_id="get_record",
                parameters={"path.record_id": "record_id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List guidance scopes",
        description="Return one bounded page of ordered optional guidance records eligible for this project.",
    )
    def find_guidance_scopes(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        query: Query[schemas.FindPage],
    ):
        return DjangoRequest.resolve(request, ProjectsService).find_guidance_scope_page(
            project_id,
            query.offset,
            query.limit,
        )

    @route.put(
        "/{project_id}/guidance-scopes",
        response=list[schemas.GuidanceScope],
        operation_id="replace_guidance_scopes",
        summary="Replace guidance scopes",
        description="Replace the project's ordered allow-list of optional guidance records.",
    )
    def replace_guidance_scopes(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.ReplaceGuidanceScopes,
    ):
        return list(
            DjangoRequest.resolve(request, ProjectsService).replace_guidance_scopes(
                project_id,
                tuple(body.record_ids),
            )
        )

    @siren_pagination(
        http_get,
        "/{project_id}/guidance-relationships",
        response=schemas.GuidanceRelationshipPage,
        operation_id="find_guidance_relationships",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
        item_follow_ups={
            "source_record": SirenItemFollowUp(
                operation_id="get_record",
                parameters={"path.record_id": "source_record_id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            ),
            "target_record": SirenItemFollowUp(
                operation_id="get_record",
                parameters={"path.record_id": "target_record_id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            ),
        },
        status=200,
        summary="List guidance relationships",
        description="Return one bounded page of the project's typed guidance-graph relationships.",
    )
    def find_guidance_relationships(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        query: Query[schemas.FindPage],
    ):
        return DjangoRequest.resolve(request, ProjectsService).find_guidance_relationship_page(
            project_id,
            query.offset,
            query.limit,
        )

    @route.put(
        "/{project_id}/guidance-relationships",
        response=list[schemas.GuidanceRelationship],
        operation_id="replace_guidance_relationships",
        summary="Replace guidance relationships",
        description="Replace the project's complete typed guidance-graph relationship set.",
    )
    def replace_guidance_relationships(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.ReplaceGuidanceRelationships,
    ):
        return list(
            DjangoRequest.resolve(request, ProjectsService).replace_guidance_relationships(
                project_id,
                tuple(
                    GuidanceRelationshipInput.model_validate(item, from_attributes=True) for item in body.relationships
                ),
            )
        )

    @route.post(
        "/discoveries",
        permissions=[ReadSecurityPermission],
        response=schemas.DiscoveredProject,
        operation_id="discover_project",
        summary="Discover a project",
        description="Detect the language and package manager used by a project directory.",
    )
    def discover(self, request, body: schemas.DiscoverProject):
        return DjangoRequest.resolve(request, ProjectsService).discover_project(body.root)

    @siren_pagination(
        http_get,
        "",
        response=schemas.ProjectPage,
        operation_id="find_projects",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={},
        item_follow_ups={
            "project": SirenItemFollowUp(
                operation_id=ProjectOperation.READ.value,
                parameters={"path.project_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List projects",
        description="Return one bounded page of registered project references.",
    )
    def find_all(self, request, query: Query[schemas.FindPage]):
        return DjangoRequest.resolve(request, ProjectsService).find_project_page(query.offset, query.limit)

    @route.post(
        "/root-search-results",
        permissions=[ReadSecurityPermission],
        response=schemas.Project,
        operation_id="find_project_by_root",
        summary="Find a project by root",
        description="Find a registered project by its exact root path.",
    )
    def find_by_root(self, request, body: schemas.FindProjectByRoot):
        return DjangoRequest.resolve(request, ProjectsService).find_project_by_root(body.root)

    @route.post(
        "/workspace-resolutions",
        permissions=[ReadSecurityPermission],
        response=schemas.WorkspaceResolution,
        operation_id="resolve_workspace",
        summary="Resolve a workspace",
        description="Resolve an exact normalized local root to its workspace binding and logical project.",
    )
    def resolve_workspace(self, request, body: schemas.FindProjectByRoot):
        return DjangoRequest.resolve(request, ProjectsService).resolve_workspace(body.root)

    @route.post(
        "",
        response={201: schemas.WorkspaceResolution},
        operation_id="register_project",
        summary="Register a project",
        description="Register a discovered project with its architecture configuration and supporting records.",
    )
    def register(self, request, body: schemas.RegisterProject):
        resolution = DjangoRequest.resolve(request, ProjectsService).register_project(
            DiscoveredProject.model_validate(body.discovery, from_attributes=True),
            body.architecture_root,
            body.scaffolding_id,
            tuple(body.record_ids),
            body.boundaries_yaml,
            body.shape_yaml,
        )
        return Status(201, resolution)

    @route.post(
        "/{project_id}/operating-contract-bindings",
        response={201: schemas.ConfiguredOperatingContractBinding},
        operation_id="bind_project_operating_contract",
        summary="Bind a project operating contract",
        description="Create the single active operating-contract binding for an unconfigured project.",
    )
    def bind_operating_contract(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.ReviewedBinding,
    ):
        binding = DjangoRequest.resolve(request, ProjectsService).bind_project_operating_contract(
            project_id,
            body.contract_id,
            body.version,
            body.update_policy,
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
            body.receipt,
        )
        return Status(201, binding)

    @route.get(
        "/{project_id}/operating-contract-binding",
        response={
            200: schemas.ConfiguredOperatingContractBinding,
            409: schemas.UnconfiguredOperatingContractBinding,
        },
        operation_id="get_project_operating_contract_binding",
        summary="Get a project operating-contract binding",
        description="Return the configured binding and effective revision, or an explicit unconfigured state.",
    )
    def get_operating_contract_binding(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
    ):
        binding = DjangoRequest.resolve(request, ProjectsService).get_project_operating_contract_binding(project_id)
        if binding.state == OperatingContractBindingState.UNCONFIGURED:
            return Status(409, binding)
        return binding

    @route.put(
        "/{project_id}/operating-contract-binding",
        response=schemas.ConfiguredOperatingContractBinding,
        operation_id="replace_project_operating_contract_binding",
        summary="Replace a project operating-contract binding",
        description="Explicitly replace the active contract revision and update policy.",
    )
    def replace_operating_contract_binding(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.ReviewedBinding,
    ):
        return DjangoRequest.resolve(request, ProjectsService).replace_project_operating_contract_binding(
            project_id,
            body.contract_id,
            body.version,
            body.update_policy,
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
            body.receipt,
        )

    @route.post(
        "/{project_id}/workspaces/{workspace_id}/source-generations",
        response=schemas.GeneratedProjectSource,
        operation_id="generate_project_source",
        summary="Generate project source",
        description="Render the project's associated scaffolding into a project-relative destination.",
    )
    def generate_source(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        body: schemas.GenerateProjectSource,
    ):
        return DjangoRequest.resolve(request, ProjectsService).generate_source(
            project_id,
            workspace_id,
            body.destination,
            body.parameters,
        )

    @route.put(
        "/{project_id}/workspaces/{workspace_id}/agent-instructions",
        response=schemas.GeneratedProjectSource,
        operation_id="install_workspace_agent_instructions",
        summary="Install workspace agent instructions",
        description="Write Enclosure's packaged AGENTS.md to the registered workspace root.",
    )
    def install_agent_instructions(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).install_workspace_agent_instructions(
            project_id,
            workspace_id,
        )

    @siren_pagination(
        http_get,
        "/{project_id}/architecture-configurations",
        response=schemas.ArchitectureConfigurationPage,
        operation_id="find_project_architecture_configurations",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
        item_follow_ups={
            "configuration": SirenItemFollowUp(
                operation_id="get_project_architecture_configuration",
                parameters={"path.configuration_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
                item_collection="items",
            )
        },
        status=200,
        summary="List project architecture configurations",
        description="Return one bounded page of compact architecture-configuration references.",
    )
    def find_architecture_configurations(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        query: Query[schemas.FindPage],
    ):
        return DjangoRequest.resolve(request, ProjectsService).find_project_architecture_configuration_page(
            project_id,
            query.offset,
            query.limit,
        )

    @siren_follow_ups(
        http_get,
        "/{project_id}/architecture-configurations/{configuration_id}",
        response=schemas.ProjectArchitectureConfiguration,
        operation_id="get_project_architecture_configuration",
        follow_ups={
            "boundaries": SirenFollowUp(
                operation_id="read_project_architecture_configuration_content",
                parameters={
                    "path.configuration_id": "id",
                    "query.document": "boundaries_document",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
            ),
            "shape": SirenFollowUp(
                operation_id="read_project_architecture_configuration_content",
                parameters={
                    "path.configuration_id": "id",
                    "query.document": "shape_document",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
            ),
        },
        status=200,
        summary="Get project architecture configuration",
        description="Return one project's Modwire boundary and architecture-shape configuration.",
    )
    def get_architecture_configuration(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        configuration_id: Annotated[str, Path(description="Architecture configuration identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).get_project_architecture_configuration(
            project_id,
            configuration_id,
        )

    @SirenContinuation(
        http_get,
        "/{project_id}/architecture-configurations/{configuration_id}/content",
        response=schemas.ArchitectureConfigurationContent,
        operation_id="read_project_architecture_configuration_content",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "configuration_id": SirenSourceInput(location="path", name="configuration_id"),
            "document": SirenSourceInput(location="query", name="document"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read architecture configuration content",
        description="Read one bounded page from a revision-pinned architecture configuration document.",
    )
    def read_architecture_configuration_content(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        configuration_id: Annotated[str, Path(description="Architecture configuration identifier.")],
        query: Query[schemas.ReadArchitectureConfigurationContent],
    ):
        return DjangoRequest.resolve(request, ProjectsService).read_project_architecture_configuration_content(
            project_id,
            configuration_id,
            query.document,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @route.get(
        "/{project_id}/accepted-diagram",
        response=AcceptedDiagramView,
        operation_id="get_accepted_diagram",
        summary="Read accepted diagram",
        description="Read the diagram pinned by an immutable project architecture publication.",
    )
    def accepted_diagram(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        publication_id: Annotated[str, Query(description="Immutable architecture publication identifier.")],
        unit_key: Annotated[str, Query(description="Unit within the publication.")],
        diagram_id: Annotated[str, Query(description="Archived diagram identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).accepted_diagram(
            project_id, publication_id, unit_key, diagram_id
        )

    @route.get(
        "/{project_id}/accepted-coverage",
        response=AcceptedCoverageView,
        operation_id="get_accepted_coverage",
        summary="Read accepted coverage",
        description="Read the coverage pinned by an immutable project architecture publication.",
    )
    def accepted_coverage(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        publication_id: Annotated[str, Query(description="Immutable architecture publication identifier.")],
        unit_key: Annotated[str, Query(description="Inventory root key within the publication.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).accepted_coverage(project_id, publication_id, unit_key)

    @route.get(
        "/{project_id}/conformance-outline",
        response=ProjectConformanceOutline,
        operation_id="get_project_conformance_outline",
        summary="Read the project conformance outline",
        description="Read accepted file and symbol placements for the project browser.",
    )
    def conformance_outline(self, request, project_id: Annotated[str, Path(description="Project identifier.")]):
        return DjangoRequest.resolve(request, ProjectsService).conformance_outline(project_id)

    @route.get(
        "/{project_id}/workspaces/{workspace_id}/conformance-result/latest",
        response=LatestWorkspaceCheck,
        operation_id="get_latest_workspace_check",
        summary="Read the last completed workspace check",
        description="Read retained structural evidence and its timestamp without scanning or activating the workspace.",
    )
    def latest_workspace_check(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).latest_workspace_check(project_id, workspace_id)

    @route.get(
        "/{project_id}/workspaces/{workspace_id}/conformance-result",
        response=WorkspaceConformanceResult,
        operation_id="check_workspace_conformance",
        summary="Check workspace conformance",
        description="Validate retained evidence or run project health when a fresh comparison is required.",
    )
    def workspace_conformance(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).workspace_conformance(project_id, workspace_id)

    @route.get(
        "/{project_id}",
        response=schemas.Project,
        operation_id=ProjectOperation.READ.value,
        summary="Get a project",
        description="Return a registered project.",
    )
    def get(self, request, project_id: Annotated[str, Path(description="Project identifier.")]):
        return DjangoRequest.resolve(request, ProjectsService).get_project(project_id)

    @siren_pagination(
        http_get,
        "/{project_id}/workspaces",
        response=schemas.WorkspacePage,
        operation_id="find_workspaces",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
        item_follow_ups={
            "workspace": SirenItemFollowUp(
                operation_id="get_workspace",
                parameters={"path.workspace_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={"project_id": SirenSourceInput(location="path", name="project_id")},
                item_collection="items",
            ),
        },
        status=200,
        summary="List project workspaces",
        description="Return one bounded page of explicit local workspace bindings for the logical project.",
    )
    def find_workspaces(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        query: Query[schemas.FindPage],
    ):
        return DjangoRequest.resolve(request, ProjectsService).find_workspace_page(
            project_id,
            query.offset,
            query.limit,
        )

    @route.post(
        "/{project_id}/workspaces",
        response={201: schemas.WorkspaceBinding},
        operation_id="bind_workspace",
        summary="Bind a workspace",
        description="Explicitly associate a normalized local checkout with the logical project.",
    )
    def bind_workspace(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.WriteWorkspaceBinding,
    ):
        workspace = DjangoRequest.resolve(request, ProjectsService).bind_workspace(
            project_id,
            body.root,
            body.architecture_root,
        )
        return Status(201, workspace)

    @route.get(
        "/{project_id}/workspaces/{workspace_id}",
        response=schemas.WorkspaceBinding,
        operation_id="get_workspace",
        summary="Get a workspace binding",
        description="Return one project-scoped local workspace binding.",
    )
    def get_workspace(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).get_workspace(project_id, workspace_id)

    @route.put(
        "/{project_id}/workspaces/{workspace_id}",
        response=schemas.WorkspaceBinding,
        operation_id="replace_workspace",
        summary="Replace a workspace binding",
        description="Move or rebind a local workspace using optimistic concurrency.",
    )
    def replace_workspace(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        body: schemas.ReplaceWorkspaceBinding,
    ):
        return DjangoRequest.resolve(request, ProjectsService).replace_workspace(
            project_id,
            workspace_id,
            body.root,
            body.architecture_root,
            body.expected_revision,
        )

    @route.delete(
        "/{project_id}/workspaces/{workspace_id}",
        response={204: None},
        operation_id="delete_workspace",
        summary="Delete a workspace binding",
        description="Remove a project workspace using optimistic concurrency.",
    )
    def delete_workspace(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        body: schemas.DeleteWorkspaceBinding,
    ):
        DjangoRequest.resolve(request, ProjectsService).delete_workspace(
            project_id,
            workspace_id,
            body.expected_revision,
        )
        return Status(204, None)

    @route.get(
        "/{project_id}/workspaces/{workspace_id}/status",
        response=schemas.WorkspaceStatus,
        operation_id="inspect_workspace",
        summary="Inspect a workspace",
        description="Derive current local workspace availability without persisting filesystem state.",
    )
    def inspect_workspace(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).inspect_workspace(project_id, workspace_id)

    @route.put(
        "/{project_id}",
        response=schemas.Project,
        operation_id="update_project",
        summary="Update a project",
        description="Replace a project's discovery data and architecture configuration.",
    )
    def update(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        body: schemas.UpdateProject,
    ):
        return DjangoRequest.resolve(request, ProjectsService).update_project(
            project_id,
            body.title,
            DetectedStack.model_validate(body.stack, from_attributes=True),
            body.scaffolding_id,
            body.boundaries_yaml,
            body.shape_yaml,
        )

    @siren_follow_ups(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/health-violations",
        response=ProjectHealthReport,
        operation_id="check_project_health",
        follow_ups={
            "failures": SirenFollowUp(
                operation_id="read_project_health_findings",
                parameters={
                    "query.kind": "failure_kind",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={
                    "project_id": SirenSourceInput(location="path", name="project_id"),
                    "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
                },
            ),
            "advisories": SirenFollowUp(
                operation_id="read_project_health_findings",
                parameters={
                    "query.kind": "advisory_kind",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={
                    "project_id": SirenSourceInput(location="path", name="project_id"),
                    "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
                },
            ),
            "architecture_findings": SirenFollowUp(
                operation_id="read_architecture_health_findings",
                parameters={"query.expected_revision": "revision"},
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={
                    "project_id": SirenSourceInput(location="path", name="project_id"),
                    "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
                },
            ),
            "architecture_omissions": SirenFollowUp(
                operation_id="read_architecture_health_omissions",
                parameters={"query.expected_revision": "revision"},
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={
                    "project_id": SirenSourceInput(location="path", name="project_id"),
                    "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
                },
            ),
        },
        status=200,
        summary="Check project health",
        description=(
            "Evaluate gating architecture rules, accepted-contract conformance, and project-guidance integrity, "
            "and return the typed structural comparison."
        ),
    )
    def check_health(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
    ):
        report = DjangoRequest.resolve(request, ProjectsService).check_health(project_id, workspace_id)
        return report

    @SirenContinuation(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/architecture-health-findings",
        response=ArchitectureFindingPage,
        operation_id="read_architecture_health_findings",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read architecture health findings",
        description="Read typed structural findings for one exact project health revision.",
    )
    def read_architecture_health_findings(
        self,
        request: HttpRequest,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        query: Query[schemas.ReadArchitectureHealthPage],
    ) -> ArchitectureFindingPage:
        page = DjangoRequest.resolve(request, ProjectsService).read_architecture_health_findings(
            project_id,
            workspace_id,
            query.expected_revision,
            query.offset,
            query.limit,
        )
        return page

    @SirenContinuation(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/health-findings",
        response=HealthFindingPage,
        operation_id="read_project_health_findings",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
            "kind": SirenSourceInput(location="query", name="kind"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read project health findings",
        description="Read one bounded page from a revision-pinned health-finding collection.",
    )
    def read_health_findings(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        query: Query[schemas.ReadHealthFindings],
    ):
        page = DjangoRequest.resolve(request, ProjectsService).read_health_findings(
            project_id,
            workspace_id,
            query.kind,
            query.expected_revision,
            query.offset,
            query.limit,
        )
        return page

    @siren_follow_ups(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/insights",
        response=schemas.InsightsReport,
        operation_id="read_project_insights",
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_project_insight_content",
                parameters={"query.expected_revision": "revision"},
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={
                    "project_id": SirenSourceInput(location="path", name="project_id"),
                    "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
                },
            )
        },
        status=200,
        summary="Read project insights",
        description="Evaluate non-gating architecture rules for a registered project.",
    )
    def read_insights(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
    ):
        return DjangoRequest.resolve(request, ProjectsService).read_insights(project_id, workspace_id)

    @SirenContinuation(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/insights/pages",
        response=schemas.InsightPage,
        operation_id="read_project_insight_page",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
            "path": SirenSourceInput(location="query", name="path"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read a project insight page",
        description="Read one bounded projected collection from a revision-pinned project insights report.",
    )
    def read_insight_page(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        query: Query[schemas.ReadInsightPage],
    ):
        return DjangoRequest.resolve(request, ProjectsService).read_insight_page(
            project_id,
            workspace_id,
            query.path,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @SirenContinuation(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/insights/content",
        response=schemas.InsightContentPage,
        operation_id="read_project_insight_content",
        continuation={
            "section_offset": "next_section_offset",
            "item_offset": "next_item_offset",
            "limit": "limit",
        },
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read project insight content",
        description="Read the next bounded section from a revision-pinned project insights report.",
    )
    def read_insight_content(
        self,
        request,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        query: Query[schemas.ReadInsightContent],
    ):
        return DjangoRequest.resolve(request, ProjectsService).read_insight_content(
            project_id,
            workspace_id,
            query.expected_revision,
            query.section_offset,
            query.item_offset,
            query.limit,
        )

    @SirenContinuation(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/architecture-health-receipts",
        response=ArchitectureReceiptPage,
        operation_id="read_architecture_health_receipts",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read architecture health receipts",
        description="Read typed structural receipts for one exact project health revision.",
    )
    def read_architecture_health_receipts(
        self,
        request: HttpRequest,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        query: Query[schemas.ReadArchitectureHealthPage],
    ) -> ArchitectureReceiptPage:
        page = DjangoRequest.resolve(request, ProjectsService).read_architecture_health_receipts(
            project_id,
            workspace_id,
            query.expected_revision,
            query.offset,
            query.limit,
        )
        return page

    @SirenContinuation(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/architecture-health-omissions",
        response=ArchitectureOmissionPage,
        operation_id="read_architecture_health_omissions",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read architecture health omissions",
        description="Read typed structural omissions for one exact project health revision.",
    )
    def read_architecture_health_omissions(
        self,
        request: HttpRequest,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        query: Query[schemas.ReadArchitectureHealthPage],
    ) -> ArchitectureOmissionPage:
        page = DjangoRequest.resolve(request, ProjectsService).read_architecture_health_omissions(
            project_id,
            workspace_id,
            query.expected_revision,
            query.offset,
            query.limit,
        )
        return page

    @SirenContinuation(
        http_get,
        "/{project_id}/workspaces/{workspace_id}/architecture-health-evidence",
        response=ArchitectureEvidencePage,
        operation_id="read_architecture_health_evidence",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "project_id": SirenSourceInput(location="path", name="project_id"),
            "workspace_id": SirenSourceInput(location="path", name="workspace_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read architecture health evidence",
        description="Read typed structural evidence for one exact project health revision.",
    )
    def read_architecture_health_evidence(
        self,
        request: HttpRequest,
        project_id: Annotated[str, Path(description="Project identifier.")],
        workspace_id: Annotated[str, Path(description="Workspace-binding identifier.")],
        query: Query[schemas.ReadArchitectureHealthPage],
    ) -> ArchitectureEvidencePage:
        page = DjangoRequest.resolve(request, ProjectsService).read_architecture_health_evidence(
            project_id,
            workspace_id,
            query.expected_revision,
            query.offset,
            query.limit,
        )
        return page
