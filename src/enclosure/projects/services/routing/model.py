from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from ..adapters.model import WorkspaceGuidance
from ..health.model import GuidanceRequirement


class GuidanceReason(StrEnum):
    OPERATING_CONTRACT = "operating-contract"
    TASK_APPLICABLE = "task-applicable"
    PROJECT_DEFAULT = "project-default"


class GuidanceScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    project_id: str
    record_id: str
    position: int


class GuidanceScopePage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    items: tuple[GuidanceScope, ...]
    has_more: bool
    next_offset: int
    limit: int


class GuidanceCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    guidance: WorkspaceGuidance
    position: int


class GuidanceBudget(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    selected: tuple[GuidanceCandidate, ...]
    omitted_ids: tuple[str, ...]
    used_characters: int
    limit_characters: int


class GuidanceRouteItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    guidance: WorkspaceGuidance
    requirement: GuidanceRequirement
    reason: GuidanceReason


class GuidanceRoute(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    items: tuple[GuidanceRouteItem, ...]
    missing_mandatory_ids: tuple[str, ...]
    omitted_optional_ids: tuple[str, ...]
    used_optional_characters: int
    optional_character_limit: int
