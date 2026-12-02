from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict
from wireup import injectable

from ...errors import ProjectsError
from ..architecture_manifests.comparison.model import (
    ArchitectureComparison,
    ArchitectureComparisonConclusion,
    ArchitectureFindingDocument,
)
from .model import HealthOutcome, HealthReport, HealthReportSummary, ProjectHealthReport


class ArchitectureHealthGateDecision(StrEnum):
    CONFORMS_PASS = "conforms-pass"
    DOES_NOT_CONFORM_FAIL = "does-not-conform-fail"
    UNVERIFIED_FAIL = "unverified-fail"


@injectable
@dataclass(frozen=True)
class ArchitectureHealthGate:
    def decide(self, conclusion: ArchitectureComparisonConclusion) -> ArchitectureHealthGateDecision:
        return {
            ArchitectureComparisonConclusion.CONFORMS: ArchitectureHealthGateDecision.CONFORMS_PASS,
            ArchitectureComparisonConclusion.DOES_NOT_CONFORM: ArchitectureHealthGateDecision.DOES_NOT_CONFORM_FAIL,
            ArchitectureComparisonConclusion.UNVERIFIED: ArchitectureHealthGateDecision.UNVERIFIED_FAIL,
        }[conclusion]


class ArchitectureFindingPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    revision: str
    offset: int
    limit: int
    total: int
    items: tuple[ArchitectureFindingDocument, ...]
    has_more: bool
    next_offset: int


@injectable
@dataclass(frozen=True)
class ArchitectureHealthReportService:
    gate: ArchitectureHealthGate

    def compose(self, report: HealthReport, comparison: ArchitectureComparison) -> ProjectHealthReport:
        passes = self.gate.decide(comparison.conclusion) == ArchitectureHealthGateDecision.CONFORMS_PASS
        count = comparison.failed_count + comparison.unverified_count
        return ProjectHealthReport(
            revision=report.revision,
            outcome=report.outcome if passes else HealthOutcome.GATING_FAILURE,
            healthy=report.healthy and passes,
            reports=(
                *report.reports,
                HealthReportSummary(
                    id="architecture-conformance",
                    title="Architecture structural conformance",
                    failure_count=count,
                    advisory_count=0,
                ),
            ),
            failure_count=report.failure_count + count,
            advisory_count=report.advisory_count,
            failure_kind=report.failure_kind,
            advisory_kind=report.advisory_kind,
            targets=report.targets,
            next_actions=report.next_actions,
            failures=report.failures,
            advisories=report.advisories,
            comparison=comparison,
        )

    def read_findings(
        self, report: ProjectHealthReport, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureFindingPage:
        if report.revision != expected_revision:
            raise ProjectsError("Project health changed; check it again before requesting architecture findings.")
        findings = report.comparison.findings
        if offset < 0 or offset > len(findings) or limit < 1:
            raise ProjectsError("Architecture finding offset and limit must identify a valid bounded page.")
        items = findings[offset : offset + limit]
        next_offset = offset + len(items)
        return ArchitectureFindingPage(
            revision=report.revision,
            offset=offset,
            limit=limit,
            total=len(findings),
            items=items,
            has_more=next_offset < len(findings),
            next_offset=next_offset,
        )
