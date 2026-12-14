from dataclasses import dataclass

from pydantic import ValidationError
from wireup import injectable

from .....shared.contracts.comparison import (
    ArchitectureComparison,
    ArchitectureFindingDocument,
    AssertionReceipt,
    OmittedAssertion,
)
from .....shared.contracts.evidence import ArchitectureEvidencePage, SourceEvidenceRecord
from .....shared.contracts.health import (
    HealthFindingDocument,
    HealthFindingKind,
    HealthFindingPage,
    HealthOutcome,
    HealthReport,
    HealthReportSummary,
    ProjectHealthReport,
)
from .....shared.contracts.reporting import (
    ArchitectureFindingPage,
    ArchitectureHealthGateDecision,
    ArchitectureOmissionPage,
    ArchitectureReceiptPage,
)
from ....errors import HealthArtifactUnavailable
from ...health.artifacts.model import StoredHealthPage
from .gate import ArchitectureHealthGate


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

    def read_findings(self, page: StoredHealthPage) -> ArchitectureFindingPage:
        try:
            items = tuple(ArchitectureFindingDocument.model_validate_json(item) for item in page.items)
        except ValidationError as error:
            raise HealthArtifactUnavailable("Stored health content cannot be read; run a new health check.") from error
        return ArchitectureFindingPage(
            revision=page.revision,
            offset=page.offset,
            limit=page.limit,
            total=page.total,
            items=items,
            has_more=page.has_more,
            next_offset=page.next_offset,
        )

    def read_receipts(self, page: StoredHealthPage) -> ArchitectureReceiptPage:
        try:
            items = tuple(AssertionReceipt.model_validate_json(item) for item in page.items)
        except ValidationError as error:
            raise HealthArtifactUnavailable("Stored health content cannot be read; run a new health check.") from error
        return ArchitectureReceiptPage(
            revision=page.revision,
            offset=page.offset,
            limit=page.limit,
            total=page.total,
            items=items,
            has_more=page.has_more,
            next_offset=page.next_offset,
        )

    def read_evidence(self, page: StoredHealthPage) -> ArchitectureEvidencePage:
        try:
            items = tuple(SourceEvidenceRecord.model_validate_json(item) for item in page.items)
        except ValidationError as error:
            raise HealthArtifactUnavailable("Stored health content cannot be read; run a new health check.") from error
        return ArchitectureEvidencePage(
            revision=page.revision,
            offset=page.offset,
            limit=page.limit,
            total=page.total,
            items=items,
            has_more=page.has_more,
            next_offset=page.next_offset,
        )

    def read_omissions(self, page: StoredHealthPage) -> ArchitectureOmissionPage:
        try:
            items = tuple(OmittedAssertion.model_validate_json(item) for item in page.items)
        except ValidationError as error:
            raise HealthArtifactUnavailable("Stored omissions cannot be read; run a new health check.") from error
        return ArchitectureOmissionPage(
            revision=page.revision,
            offset=page.offset,
            limit=page.limit,
            total=page.total,
            items=items,
            has_more=page.has_more,
            next_offset=page.next_offset,
        )

    def read_health_findings(self, page: StoredHealthPage, kind: HealthFindingKind) -> HealthFindingPage:
        try:
            items = tuple(HealthFindingDocument.model_validate_json(item) for item in page.items)
        except ValidationError as error:
            raise HealthArtifactUnavailable("Stored health content cannot be read; run a new health check.") from error
        return HealthFindingPage(
            revision=page.revision,
            kind=kind,
            offset=page.offset,
            limit=page.limit,
            total=page.total,
            items=items,
            has_more=page.has_more,
            next_offset=page.next_offset,
        )
