from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property
from typing import TypedDict

from modwire.application import QueryableCodeMap, SourceObservation
from pydantic import BaseModel, ConfigDict, JsonValue

from ....shared.contracts.comparison import ArchitectureComparison
from ....shared.contracts.correspondence import SourceScan
from ....shared.contracts.evidence import SourceEvidenceRecord
from ....shared.contracts.health_storage import HealthSourceRevision


class ArchitectureReportMetadata(TypedDict):
    id: str
    title: str
    description: str
    model: str
    path: str
    order: int
    children: list["ArchitectureReportMetadata"]


class ShapeFindingInput(TypedDict):
    source_id: str
    rule_name: str
    actual: int | str | bool
    limit: int | str | bool
    realm: str
    symbol_kind: str
    symbol_name: str


class FlowFindingInput(TypedDict):
    violation_type: str
    path: list[str]
    violation_index: int
    rule_name: str
    message: str
    source_module: str
    target_module: str


class GuidanceFindingInput(TypedDict):
    rule: str
    source_id: str
    guidance_ids: list[str]
    message: str
    remediation: str


class HotspotInput(TypedDict):
    source_id: str
    incoming_count: int
    outgoing_count: int
    pressure_score: int


class ClusterInput(TypedDict):
    name: str
    files: list[str]
    incoming_count: int
    outgoing_count: int
    pressure_score: int
    top_files: list[str]


class HotspotReportInput(TypedDict):
    hotspots: list[HotspotInput]


class ClusterReportInput(TypedDict):
    clusters: list[ClusterInput]


class CoherenceReportInput(TypedDict):
    roots: list[str]
    leaves: list[str]
    isolated: list[str]
    external_dependencies: list[str]


class CallableInput(TypedDict):
    source_callable: str
    calls: list[str]
    callers: list[str]


class CallableReportInput(TypedDict):
    entries: list[CallableInput]


class ExportInput(TypedDict):
    source_id: str
    name: str
    kind: str
    crossing_type: str
    reason: str


class ExportReportInput(TypedDict):
    unused_exports: list[ExportInput]


class ArchitectureGroupInput(TypedDict):
    name: str
    source_ids: list[str]


class ArchitectureMapReportInput(TypedDict):
    metadata: ArchitectureReportMetadata
    modules: list[ArchitectureGroupInput]
    layers: list[ArchitectureGroupInput]
    unknown_files: list[str]


class InsightReportInput(TypedDict):
    metadata: ArchitectureReportMetadata
    hotspots: HotspotReportInput
    clusters: ClusterReportInput
    coherence: CoherenceReportInput
    callables: CallableReportInput
    exports: ExportReportInput


class ReportValue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class HealthReportSet(ReportValue):
    healthy: bool
    reports: tuple[dict[str, JsonValue], ...]
    comparison: ArchitectureComparison


class ArchitectureSource(ReportValue):
    project_id: str
    workspace_id: str
    architecture_root: str
    report_language: str
    boundaries_yaml: str
    shape_yaml: str


@dataclass(frozen=True)
class ArchitectureSourceObservation:
    scan: SourceScan
    observation: SourceObservation

    @cached_property
    def source_digest(self) -> str:
        return self.observation.identity().digest


@dataclass(frozen=True)
class ArchitectureCodeMapObservation:
    code_map: QueryableCodeMap
    source: ArchitectureSourceObservation

    @property
    def source_digest(self) -> str:
        return self.source.source_digest


class ArchitectureReportObservation(ReportValue):
    reports: tuple[dict[str, JsonValue], ...]
    source_digest: str


class ArchitectureHealthResult(ReportValue):
    healthy: bool
    reports: tuple[dict[str, JsonValue], ...]
    comparison: ArchitectureComparison
    evidence: tuple[SourceEvidenceRecord, ...]
    source_revision: HealthSourceRevision


class InsightFindingKind(StrEnum):
    HOTSPOT = "hotspot"
    CLUSTER = "cluster"


class InsightSection(ReportValue):
    path: str
    total: int


class InsightFinding(ReportValue):
    kind: InsightFindingKind
    area: str
    pressure_score: float
    incoming_count: int
    outgoing_count: int


class InsightReportSet(ReportValue):
    project_id: str
    workspace_id: str
    revision: str
    reports: tuple[dict[str, JsonValue], ...]


class InsightsReport(ReportValue):
    project_id: str
    workspace_id: str
    revision: str
    report_count: int
    reports: tuple[dict[str, JsonValue], ...]
    sections: tuple[InsightSection, ...]
    affected_areas: tuple[str, ...]
    top_findings: tuple[InsightFinding, ...]


class InsightPage(ReportValue):
    project_id: str
    workspace_id: str
    revision: str
    path: str
    offset: int
    limit: int
    total: int
    items: tuple[JsonValue, ...]
    has_more: bool
    next_offset: int


class InsightContentPage(ReportValue):
    revision: str
    section_offset: int
    path: str
    item_offset: int
    limit: int
    section_total: int
    items: tuple[JsonValue, ...]
    has_more: bool
    next_section_offset: int
    next_item_offset: int
