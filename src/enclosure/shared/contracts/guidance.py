from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .operating import OperatingContractReference, OperatingContractUpdatePolicy


class GuidanceRelationshipKind(StrEnum):
    PREREQUISITE = "prerequisite"
    CONTAINMENT = "containment"
    REFINEMENT = "refinement"
    ESCALATION = "escalation"


class GuidanceOperation(StrEnum):
    UPDATE = "record.update"
    RESTORE = "record.restore"
    DELETE = "record.delete"
    PUBLISH = "publish"
    SCHEMA = "category.schema"


class AffectedProject(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(description="Identifier of a project affected by the proposal.")
    title: str = Field(description="Project name shown to the reviewer.")
    href: str = Field(default="", description="Browser destination for this project.")
    workspaces: tuple[str, ...] = Field(default=(), description="Workspace roots identifying the affected project.")
    effects: tuple[str, ...] = Field(default=(), description="Effects of the proposed change on this project.")


class AffectedScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(description="Guidance scope identifier.")
    project_id: str = Field(description="Project that owns the scope.")
    position: int = Field(description="Position in the project guidance order.")
    record_id: str = Field(description="Record selected by the scope.")


class AffectedRelationship(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(description="Guidance relationship identifier.")
    project_id: str = Field(description="Project that owns the relationship.")
    source_record_id: str = Field(description="Record at the start of the relationship.")
    target_record_id: str = Field(description="Record at the end of the relationship.")
    kind: GuidanceRelationshipKind = Field(description="How the two records are related.")


class AffectedContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(description="Operating contract identifier.")
    title: str = Field(description="Operating contract name shown to the reviewer.")


class AffectedRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(description="Immutable publication identifier.")
    contract_id: str = Field(description="Contract that owns this revision.")
    version: int = Field(description="Revision number within the contract.")


class AffectedBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    project_id: str = Field(description="Project using the contract.")
    contract: AffectedContract = Field(description="Operating contract selected by the project.")
    update_policy: OperatingContractUpdatePolicy = Field(
        description="Whether the project follows new publications or stays pinned."
    )
    bound_revision: int = Field(description="Revision selected when the binding was saved.")
    effective_revision: AffectedRevision = Field(description="Revision currently used by the project.")


class GuidanceSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    label: str = Field(description="Named guidance source and its role in the change.")
    href: str = Field(description="Browser destination for inspecting this source.")


class GuidanceChange(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    operation: GuidanceOperation | OperatingContractUpdatePolicy = Field(description="Proposed operation.")
    previous_references: tuple[OperatingContractReference, ...] = Field(
        default=(), description="Ordered references before publication or rebinding."
    )
    references: tuple[OperatingContractReference, ...] = Field(
        default=(), description="Exact resolved references proposed for publication or rebinding."
    )
    proposed_bindings: tuple[AffectedBinding, ...] = Field(
        default=(), description="Bindings after the requested change."
    )
    target: str = Field(description="Record, contract or project targeted by the operation.")
    payload_digest: str = Field(description="Fingerprint of the exact proposal and its base.")
    sources: tuple[GuidanceSource, ...] = Field(default=(), description="Sources to inspect before approving.")
    differences: tuple[str, ...] = Field(description="Ordered changes for the reviewer to inspect.")


class GuidanceImpact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    incomplete_history: bool = Field(default=False, description="Earlier routing history cannot be fully verified.")
    projects: tuple[AffectedProject, ...] = Field(description="Projects that consume the affected guidance.")
    scopes: tuple[AffectedScope, ...] = Field(description="Direct project references to affected records.")
    relationships: tuple[AffectedRelationship, ...] = Field(
        description="Guidance relationships that involve affected records."
    )
    contracts: dict[str, GuidanceSource] = Field(
        default_factory=dict, description="Operating contracts in the review, including unbound publications."
    )
    revisions: tuple[AffectedRevision, ...] = Field(
        description="Published revisions that reference the affected guidance."
    )
    bindings: tuple[AffectedBinding, ...] = Field(
        description="Project bindings with their pinned or follow-latest behavior."
    )

    def has_authority(self) -> bool:
        return self.incomplete_history or bool(self.projects or self.revisions)


class GuidanceProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    change: GuidanceChange = Field(description="Exact change under review.")
    impact: GuidanceImpact = Field(description="Affected projects and published guidance.")
    receipt: str = Field(description="Single-use receipt for this proposal, actor and audience.")
    requires_approval: bool = Field(description="Whether a permitted human must approve this change before saving.")


class GuidancePreview(GuidanceProposal):
    browser: str = Field(description="Browser destination for the exact review.")
