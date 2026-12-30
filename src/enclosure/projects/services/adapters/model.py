from typing import TypedDict

from pydantic import BaseModel, ConfigDict


class GuidanceContent(TypedDict, total=False):
    authority: str
    summary: str
    applies_when: list[str]
    guidance: list[str]
    checks: list[str]


class WorkspaceGuidance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    summary: str
    authority: str
    revision: str
    record_version: int
    schema_revision: int
    current_schema_revision: int
    applies_when: tuple[str, ...]
    guidance: tuple[str, ...]
    checks: tuple[str, ...]

    def budget_characters(self) -> int:
        return len(self.model_dump_json(exclude={"record_version"}))


class WorkspaceGuidanceResolution(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    guidance: tuple[WorkspaceGuidance, ...]
    missing_ids: tuple[str, ...]


class GuidanceRanking(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    available: bool
    ordered_ids: tuple[str, ...]
