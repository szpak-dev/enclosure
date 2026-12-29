from typing import Annotated, Literal

from pydantic import Field, JsonValue

from ...shared.contracts.architecture import ArchitectureContractUnitInput, ArchitectureInventory
from ...shared.contracts.health import HealthFindingKind
from ...shared.contracts.health_storage import HealthArtifactLimit
from ...shared.contracts.operating import OperatingContractBindingState, OperatingContractReferenceKind
from ...shared.schemas import StrictSchema


class DiscoverProject(StrictSchema):
    root: str = Field(description="Absolute path to the project directory.")


class DetectedStack(StrictSchema):
    language: str = Field(description="Detected programming-language identifier.")
    language_version: str = Field(description="Detected programming-language version, when available.")
    package_manager: str = Field(description="Detected package-manager identifier.")


class DiscoveredProject(StrictSchema):
    root: str = Field(description="Absolute path to the project directory.")
    stack: DetectedStack = Field(description="Technology stack detected in the project directory.")


class FindProjectByRoot(StrictSchema):
    root: str = Field(description="Absolute path to the registered project directory.")


class GetWorkspaceContext(StrictSchema):
    root: str = Field(description="Absolute path to the registered project directory.")
    task: str = Field(description="Current task used to select relevant project guidance.")


class WorkspaceGuidance(StrictSchema):
    id: str = Field(description="Guidance record identifier.")
    title: str = Field(description="Guidance title.")
    summary: str = Field(description="Compact statement of the guidance purpose.")
    authority: str = Field(description="Stable authority claimed by this guidance source.")
    revision: str = Field(description="Deterministic revision of the resolved guidance source.")
    schema_revision: int = Field(description="Category schema revision assigned to this guidance source.", ge=1)
    current_schema_revision: int = Field(description="Current category schema revision.", ge=1)
    applies_when: list[str] = Field(description="Situations in which the guidance applies.")
    guidance: list[str] = Field(description="Constraints applicable to the task.")
    checks: list[str] = Field(description="Checks required before handoff.")


class WorkspaceAuthority(StrictSchema):
    kind: Literal["project-operating-contract"] = Field(description="Authority mechanism used for this response.")
    id: str = Field(description="Stable identifier of the effective authority.")
    revision: str = Field(description="Deterministic revision of the effective authority.")
    provenance: str = Field(description="Origin of the effective operating contract.")


class WorkspaceContextDiagnostic(StrictSchema):
    code: str = Field(description="Stable machine-readable readiness diagnostic code.")
    message: str = Field(description="Actionable explanation of the readiness problem.")
    guidance_ids: list[str] = Field(description="Bound guidance records affected by the diagnostic.")


class ReceiptItem(StrictSchema):
    record_id: str = Field(description="Durable guidance record identifier for get_record follow-up.")
    title: str = Field(description="Guidance title.")
    requirement: Literal["mandatory", "supplemental"] = Field(
        description="Whether the item is contract-mandated or routed supplemental guidance."
    )
    reason: Literal["operating-contract", "task-applicable", "project-default"] = Field(
        description="Stable selection reason."
    )
    explanation: str = Field(description="Stable human-readable explanation of the selection reason.")
    authority: str = Field(description="Authority claimed by the selected guidance.")
    revision: str = Field(description="Selected guidance revision.")
    checks: list[str] = Field(description="Checks contributed by the selected guidance.")


class ContextBudget(StrictSchema):
    used_optional_characters: int = Field(
        description="Characters consumed by minified serialized selected supplemental guidance."
    )
    optional_character_limit: int = Field(
        description="Maximum minified serialized characters available to supplemental guidance."
    )


class ContextCoverage(StrictSchema):
    status: Literal["complete", "partial"] = Field(description="Whether selection has omissions or diagnostics.")
    selected_count: int = Field(description="Number of selected guidance items.")
    omitted_count: int = Field(description="Number of omitted supplemental guidance items.")
    diagnostic_count: int = Field(description="Number of context diagnostics.")


class ContextOmission(StrictSchema):
    code: Literal["optional-budget-exhausted"] = Field(description="Stable omission reason code.")
    guidance_ids: list[str] = Field(description="Supplemental guidance records omitted by the context budget.")
    message: str = Field(description="Human-readable omission explanation.")


class ContextReceipt(StrictSchema):
    authority: WorkspaceAuthority = Field(description="Authority and revision used to resolve this response.")
    items: list[ReceiptItem] = Field(description="Selection receipt in effective guidance order.")
    required_checks: list[str] = Field(description="Ordered, de-duplicated checks required before handoff.")
    budget: ContextBudget = Field(description="Supplemental guidance budget accounting.")
    coverage: ContextCoverage = Field(description="Selection coverage summary.")
    omissions: list[ContextOmission] = Field(description="Explicit supplemental-guidance omissions.")
    diagnostics: list[WorkspaceContextDiagnostic] = Field(
        description="Stable reasons the response is incomplete or conflicted."
    )
    stop_condition: Literal["selected-guidance-and-checks", "resolve-context-gaps"] = Field(
        description="Condition the agent must satisfy before continuing."
    )


class WorkspaceContext(StrictSchema):
    project_id: Annotated[str, Field(description="Project identifier.")]
    root: str = Field(description="Registered project root.")
    readiness: Literal["ready", "incomplete", "conflicted"] = Field(
        description="Whether the returned context is safe to treat as complete."
    )
    guidance: list[WorkspaceGuidance] = Field(
        description="Mandatory guidance first, followed by routed optional guidance."
    )
    receipt: ContextReceipt = Field(description="Deterministic explanation of selection, coverage, and checks.")


class GuidanceScope(StrictSchema):
    id: str = Field(description="Guidance-scope identifier.")
    project_id: Annotated[str, Field(description="Project identifier.")]
    record_id: str = Field(description="Optional guidance record made eligible for this project.")
    position: int = Field(description="Deterministic fallback position within the project.", ge=1)


class ReplaceGuidanceScopes(StrictSchema):
    record_ids: list[str] = Field(description="Ordered optional guidance records eligible for routing.")


class GuidanceRelationshipInput(StrictSchema):
    source_record_id: str = Field(description="Guidance record at the relationship source.")
    target_record_id: str = Field(description="Guidance record at the relationship target.")
    kind: Literal["prerequisite", "containment", "refinement", "escalation"] = Field(
        description="Typed guidance-graph relationship."
    )


class GuidanceRelationship(GuidanceRelationshipInput):
    id: str = Field(description="Guidance-relationship identifier.")
    project_id: Annotated[str, Field(description="Project identifier.")]


class ReplaceGuidanceRelationships(StrictSchema):
    relationships: list[GuidanceRelationshipInput] = Field(
        description="Complete project-scoped guidance relationship set."
    )


class RegisterProject(StrictSchema):
    discovery: DiscoveredProject = Field(description="Detected project root and technology stack.")
    architecture_root: str = Field(description="Absolute path analyzed by the architecture rules.")
    boundaries_yaml: str = Field(description="Modwire boundary configuration in YAML.")
    shape_yaml: str = Field(description="Modwire architecture-shape configuration in YAML.")
    scaffolding_id: str = Field(description="Identifier of the scaffolding used to generate project source code.")
    record_ids: list[str] = Field(
        description="Records used to publish and bind the initial operating contract; empty leaves it unconfigured."
    )


class UpdateProject(StrictSchema):
    title: str = Field(description="Editable logical project title.", min_length=1, max_length=255)
    stack: DetectedStack = Field(description="Detected technology stack for the logical project.")
    boundaries_yaml: str = Field(description="Modwire boundary configuration in YAML.")
    shape_yaml: str = Field(description="Modwire architecture-shape configuration in YAML.")
    scaffolding_id: str = Field(description="Identifier of the scaffolding used to generate project source code.")


class PublishArchitectureContract(StrictSchema):
    inventory: ArchitectureInventory = Field(
        description="Shared roots, file policy, exclusions and assets for this publication."
    )
    units: tuple[ArchitectureContractUnitInput, ...] = Field(
        description="Ordered contract units forming the immutable project architecture publication.",
        min_length=1,
    )


class CreateOperatingContract(StrictSchema):
    title: str = Field(description="Human-readable operating-contract title.", min_length=1)
    authority: str = Field(description="Stable canonical authority owned by this contract.", min_length=1)
    provenance: str = Field(description="Origin of the contract definition.", min_length=1)


class OperatingContract(StrictSchema):
    id: str = Field(description="Operating-contract identifier.")
    title: str = Field(description="Human-readable operating-contract title.")
    authority: str = Field(description="Stable canonical authority owned by this contract.")
    provenance: str = Field(description="Origin of the contract definition.")


class OperatingContractReference(StrictSchema):
    kind: OperatingContractReferenceKind = Field(description="Referenced contract kind.")
    id: str = Field(description="Identifier owned by the referenced domain.", min_length=1)
    authority: str = Field(description="Canonical authority of the referenced contract.", min_length=1)
    revision: str = Field(description="Immutable referenced revision.", min_length=1)


class PublishOperatingContractRevision(StrictSchema):
    record_ids: list[str] = Field(description="Mandatory guidance records captured by this revision.", min_length=1)
    references: list[OperatingContractReference] = Field(
        default_factory=list,
        description="Typed policy and architecture references captured without copying their semantics.",
    )


class OperatingContractRevision(StrictSchema):
    id: str = Field(description="Published operating-contract revision identifier.")
    contract_id: str = Field(description="Owning operating-contract identifier.")
    version: int = Field(description="Contract-local immutable revision number.", ge=1)
    references: list[OperatingContractReference] = Field(description="Ordered immutable contract references.")


class WriteOperatingContractBinding(StrictSchema):
    contract_id: str = Field(description="Operating contract to bind.")
    version: int = Field(description="Published revision anchoring the binding.", ge=1)
    update_policy: Literal["pinned", "follow-latest"] = Field(
        description="Whether the effective revision stays pinned or follows later publications."
    )


class ConfiguredOperatingContractBinding(StrictSchema):
    state: Literal[OperatingContractBindingState.CONFIGURED] = Field(
        description="Discriminator for an active operating-contract binding."
    )
    project_id: Annotated[str, Field(description="Project identifier.")]
    contract: OperatingContract = Field(description="Canonical operating-contract envelope bound to the project.")
    update_policy: Literal["pinned", "follow-latest"] = Field(
        description="Policy used to resolve the effective published revision."
    )
    bound_revision: int = Field(description="Revision selected when the binding was written.", ge=1)
    effective_revision: OperatingContractRevision = Field(
        description="Published revision currently governing the project."
    )


class UnconfiguredOperatingContractBinding(StrictSchema):
    state: Literal[OperatingContractBindingState.UNCONFIGURED] = Field(
        description="Discriminator for a project without a contract binding."
    )
    project_id: Annotated[str, Field(description="Project identifier.")]


class GenerateProjectSource(StrictSchema):
    destination: str = Field(
        description="Destination directory relative to the registered project root.",
        min_length=1,
    )
    parameters: dict[str, JsonValue] = Field(description="Values for the associated scaffolding variables.")


class GeneratedProjectSource(StrictSchema):
    files: tuple[str, ...] = Field(description="Written file paths relative to the registered project root.")


class ProjectReference(StrictSchema):
    id: Annotated[str, Field(description="Project identifier.")]
    title: str = Field(description="Editable logical project title.")


class Project(StrictSchema):
    id: Annotated[str, Field(description="Project identifier.")]
    title: str = Field(description="Editable logical project title.")
    language_id: str = Field(description="Detected programming-language identifier.")
    language_version: str = Field(description="Detected programming-language version, when available.")
    package_manager_id: str = Field(description="Detected package-manager identifier.")
    scaffolding_id: str = Field(description="Identifier of the scaffolding used to generate project source code.")


class WriteWorkspaceBinding(StrictSchema):
    root: str = Field(description="Absolute path to the local project checkout.", min_length=1, max_length=1024)
    architecture_root: str = Field(
        description="Absolute local path analyzed by the architecture rules.",
        min_length=1,
        max_length=1024,
    )


class ReplaceWorkspaceBinding(WriteWorkspaceBinding):
    expected_revision: int = Field(description="Current workspace revision used for conflict detection.", ge=1)


class DeleteWorkspaceBinding(StrictSchema):
    expected_revision: int = Field(description="Current workspace revision used for conflict detection.", ge=1)


class WorkspaceBinding(WriteWorkspaceBinding):
    id: Annotated[str, Field(description="Workspace-binding identifier.")]
    project_id: Annotated[str, Field(description="Project identifier.")]
    revision: int = Field(description="Optimistic-concurrency revision.", ge=1)


class WorkspaceStatus(StrictSchema):
    workspace: WorkspaceBinding = Field(description="Inspected local workspace binding.")
    state: Literal["available", "missing_root", "missing_architecture_root"] = Field(
        description="Availability derived from the local filesystem."
    )


class WorkspaceResolution(StrictSchema):
    project: Project = Field(description="Portable logical project.")
    workspace: WorkspaceBinding = Field(description="Exact normalized local workspace binding.")


class ProjectArchitectureConfigurationReference(StrictSchema):
    id: str = Field(description="Architecture configuration identifier within the project.")
    project_id: Annotated[str, Field(description="Project identifier.")]
    revision: str = Field(description="Deterministic revision of the architecture configuration.")


class ProjectArchitectureConfiguration(ProjectArchitectureConfigurationReference):
    boundaries_yaml: str = Field(description="Modwire boundary configuration in YAML.")
    shape_yaml: str = Field(description="Modwire architecture-shape configuration in YAML.")
    boundaries_document: Literal["boundaries_yaml"] = Field(description="Document selector for boundaries YAML.")
    shape_document: Literal["shape_yaml"] = Field(description="Document selector for architecture-shape YAML.")
    boundaries_total_characters: int = Field(description="Total characters in boundaries YAML.", ge=0)
    shape_total_characters: int = Field(description="Total characters in architecture-shape YAML.", ge=0)


class FindPage(StrictSchema):
    offset: int = Field(default=0, description="Item offset at which the page starts.", ge=0)
    limit: int = Field(default=50, description="Maximum items returned by the page.", ge=1, le=100)


class ProjectPage(StrictSchema):
    items: list[ProjectReference] = Field(description="Project references in this bounded page.")
    has_more: bool = Field(description="Whether another page of projects remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class ArchitectureConfigurationPage(StrictSchema):
    items: list[ProjectArchitectureConfigurationReference] = Field(
        description="Architecture configuration references in this bounded page."
    )
    has_more: bool = Field(description="Whether another page of architecture configurations remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class ListedWorkspace(WorkspaceBinding):
    active: bool = Field(description="Whether this workspace completed the project's most recent health check.")


class WorkspacePage(StrictSchema):
    items: list[ListedWorkspace] = Field(description="Workspace bindings in this bounded page.")
    has_more: bool = Field(description="Whether another page of workspaces remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class GuidanceScopePage(StrictSchema):
    items: list[GuidanceScope] = Field(description="Guidance scopes in this bounded page.")
    has_more: bool = Field(description="Whether another page of guidance scopes remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class GuidanceRelationshipPage(StrictSchema):
    items: list[GuidanceRelationship] = Field(description="Guidance relationships in this bounded page.")
    has_more: bool = Field(description="Whether another page of guidance relationships remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class ReadArchitectureConfigurationContent(StrictSchema):
    document: Literal["boundaries_yaml", "shape_yaml"] = Field(
        description="Architecture configuration document to read."
    )
    expected_revision: str = Field(description="Configuration revision on which this read is based.")
    offset: int = Field(default=0, description="Character offset at which the bounded read starts.", ge=0)
    limit: int = Field(default=0, description="Maximum characters returned; zero selects the remainder.", ge=0)


class ArchitectureConfigurationContent(StrictSchema):
    project_id: Annotated[str, Field(description="Project identifier.")]
    configuration_id: str = Field(description="Architecture configuration identifier within the project.")
    revision: str = Field(description="Deterministic revision of the architecture configuration.")
    document: Literal["boundaries_yaml", "shape_yaml"] = Field(
        description="Architecture configuration document that was read."
    )
    offset: int = Field(description="Character offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum characters requested for this page.", ge=1)
    total_characters: int = Field(description="Total characters in the selected document.", ge=0)
    content: str = Field(description="Bounded configuration content.")
    has_more: bool = Field(description="Whether another bounded page remains.")
    next_offset: int = Field(description="Character offset for the next read.", ge=0)


class ReadHealthFindings(StrictSchema):
    kind: HealthFindingKind = Field(description="Finding collection to read.")
    expected_revision: str = Field(description="Health revision on which the read is based.")
    offset: int = Field(default=0, description="Finding offset at which the page starts.", ge=0)
    limit: int = Field(
        default=0,
        description="Maximum findings returned; zero selects the default bounded page size.",
        ge=0,
        le=HealthArtifactLimit.PAGE_MAXIMUM,
    )


class ReadArchitectureHealthPage(StrictSchema):
    expected_revision: str = Field(description="Exact health report revision on which the page request is based.")
    offset: int = Field(default=0, ge=0, description="Zero-based collection offset at which the page begins.")
    limit: int = Field(
        default=HealthArtifactLimit.PAGE_DEFAULT,
        ge=1,
        le=HealthArtifactLimit.PAGE_MAXIMUM,
        description="Maximum collection entries returned in this bounded page.",
    )


class InsightSection(StrictSchema):
    path: str = Field(description="Absolute JSON pointer for a bounded page operation.")
    total: int = Field(description="Number of items available at this path.", ge=0)


class InsightFinding(StrictSchema):
    kind: Literal["hotspot", "cluster"] = Field(description="Kind of high-pressure architecture finding.")
    area: str = Field(description="Source file or cluster affected by the finding.")
    pressure_score: float = Field(description="Relative architecture pressure score.")
    incoming_count: int = Field(description="Incoming dependency count.", ge=0)
    outgoing_count: int = Field(description="Outgoing dependency count.", ge=0)


class InsightsReport(StrictSchema):
    project_id: Annotated[str, Field(description="Project identifier.")]
    workspace_id: Annotated[str, Field(description="Workspace-binding identifier.")]
    revision: str = Field(description="Deterministic revision of the complete insights report.")
    report_count: int = Field(description="Number of complete non-gating architecture reports.", ge=0)
    reports: tuple[dict[str, JsonValue], ...] = Field(description="Complete non-gating architecture reports.")
    sections: tuple[InsightSection, ...] = Field(description="Collections available through bounded page reads.")
    affected_areas: tuple[str, ...] = Field(description="Distinct areas represented by the highest-priority findings.")
    top_findings: tuple[InsightFinding, ...] = Field(description="Highest-priority architecture findings.")


class ReadInsightPage(StrictSchema):
    path: str = Field(description="Absolute JSON pointer identifying an insight collection.", pattern=r"/")
    expected_revision: str = Field(description="Insights revision on which this read is based.")
    offset: int = Field(description="Item offset at which the bounded page starts.", ge=0)
    limit: int = Field(description="Maximum items returned by the bounded page.", ge=1, le=25)


class InsightPage(StrictSchema):
    project_id: Annotated[str, Field(description="Project identifier.")]
    workspace_id: Annotated[str, Field(description="Workspace-binding identifier.")]
    revision: str = Field(description="Deterministic revision of the complete insights report.")
    path: str = Field(description="Absolute JSON pointer identifying the paged insight collection.")
    offset: int = Field(description="Item offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=25)
    total: int = Field(description="Total items in the selected collection.", ge=0)
    items: tuple[JsonValue, ...] = Field(description="Bounded projected insight items.")
    has_more: bool = Field(description="Whether another page remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)


class ReadInsightContent(StrictSchema):
    expected_revision: str = Field(description="Insights revision on which the read is based.")
    section_offset: int = Field(default=0, description="Sequential section offset.", ge=0)
    item_offset: int = Field(default=0, description="Item offset within the selected section.", ge=0)
    limit: int = Field(default=0, description="Maximum items returned; zero selects the section remainder.", ge=0)


class InsightContentPage(StrictSchema):
    revision: str = Field(description="Deterministic revision of the complete insights report.")
    section_offset: int = Field(description="Sequential section offset read by this page.", ge=0)
    path: str = Field(description="Absolute JSON pointer for the selected insight section.")
    item_offset: int = Field(description="Item offset within the selected section.", ge=0)
    limit: int = Field(description="Maximum items selected for this page.", ge=1)
    section_total: int = Field(description="Total items in the selected section.", ge=0)
    items: tuple[JsonValue, ...] = Field(description="Bounded insight items.")
    has_more: bool = Field(description="Whether another insight-content page remains.")
    next_section_offset: int = Field(description="Section offset for the next read.", ge=0)
    next_item_offset: int = Field(description="Item offset for the next read.", ge=0)


class ReviewedPublication(PublishOperatingContractRevision):
    receipt: str = Field(min_length=1, description="Receipt for this exact publication preview.")


class ReviewedBinding(WriteOperatingContractBinding):
    receipt: str = Field(min_length=1, description="Receipt for this exact binding preview.")
