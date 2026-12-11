from dataclasses import dataclass
from time import perf_counter_ns
from typing import ClassVar
from uuid import uuid4

import structlog
from wireup import injectable

from ....shared.contracts.operating import OperatingContractReferenceKind
from ...errors import ProjectHealthCanceled, ProjectHealthTimedOut, ProjectsError
from ..architecture_manifests.service import ArchitectureManifestService
from ..reports.architecture.service import ArchitectureHealthReportService
from ..reports.model import HealthReportSet
from ..reports.service import ReportsService
from .artifacts.model import HealthArtifact, HealthEvaluationInputs
from .execution.model import HealthRunOutcome
from .execution.service import HealthExecutionService
from .validation import GuidanceHealthService


@injectable
@dataclass(frozen=True)
class ProjectHealthService:
    logger: ClassVar = structlog.get_logger(__name__)

    execution: HealthExecutionService
    reports: ReportsService
    guidance: GuidanceHealthService
    architecture_manifests: ArchitectureManifestService
    architecture_health_reports: ArchitectureHealthReportService

    def check(self, inputs: HealthEvaluationInputs) -> HealthArtifact:
        project = inputs.project
        workspace = inputs.workspace
        binding = inputs.binding
        run_id = uuid4().hex
        started_ns = perf_counter_ns()
        outcome = HealthRunOutcome.FAILED
        self.logger.info(
            "project_health_started",
            run_id=run_id,
            started_ns=started_ns,
            project_id=project.id,
            workspace_id=workspace.id,
        )
        try:
            references = tuple(
                reference
                for reference in binding.effective_revision.references
                if reference.kind == OperatingContractReferenceKind.ARCHITECTURE
                and reference.authority == f"project:{project.id}:architecture-contract"
            )
            if len(references) != 1:
                raise ProjectsError("Project health requires exactly one accepted architecture contract.")
            reference = references[0]
            manifest = self.architecture_manifests.compile(project.id, reference.id)
            if manifest.publication_revision != reference.revision:
                raise ProjectsError("The accepted architecture contract revision has drifted.")
            source = inputs.source()
            architecture = self.execution.execute(
                run_id,
                source,
                manifest,
            )
            guidance_started_ns = perf_counter_ns()
            self.logger.info(
                "project_health_guidance_started",
                run_id=run_id,
                started_ns=guidance_started_ns,
                project_id=project.id,
                workspace_id=workspace.id,
            )
            try:
                guidance = self.guidance.check(inputs.guidance)
            finally:
                guidance_finished_ns = perf_counter_ns()
                self.logger.info(
                    "project_health_guidance_terminal",
                    run_id=run_id,
                    started_ns=guidance_started_ns,
                    finished_ns=guidance_finished_ns,
                    duration_ns=guidance_finished_ns - guidance_started_ns,
                    project_id=project.id,
                    workspace_id=workspace.id,
                )
            summarization_started_ns = perf_counter_ns()
            self.logger.info(
                "project_health_summarization_started",
                run_id=run_id,
                started_ns=summarization_started_ns,
                project_id=project.id,
                workspace_id=workspace.id,
            )
            try:
                report = self.reports.summarize_health_report(
                    HealthReportSet(
                        healthy=architecture.healthy and guidance.healthy,
                        reports=(*architecture.reports, guidance.model_dump(mode="json")),
                        comparison=architecture.comparison,
                    )
                )
            finally:
                summarization_finished_ns = perf_counter_ns()
                self.logger.info(
                    "project_health_summarization_terminal",
                    run_id=run_id,
                    started_ns=summarization_started_ns,
                    finished_ns=summarization_finished_ns,
                    duration_ns=summarization_finished_ns - summarization_started_ns,
                    project_id=project.id,
                    workspace_id=workspace.id,
                )
            outcome = HealthRunOutcome.COMPLETED
            return HealthArtifact(
                evaluation=inputs,
                source_revision=architecture.source_revision,
                report=self.architecture_health_reports.compose(report, architecture.comparison),
                evidence=architecture.evidence,
            )
        except ProjectHealthCanceled:
            outcome = HealthRunOutcome.CANCELED
            raise
        except ProjectHealthTimedOut:
            outcome = HealthRunOutcome.TIMED_OUT
            raise
        except ProjectsError:
            outcome = HealthRunOutcome.REJECTED
            raise
        finally:
            finished_ns = perf_counter_ns()
            self.logger.info(
                "project_health_terminal",
                run_id=run_id,
                outcome=outcome.value,
                started_ns=started_ns,
                finished_ns=finished_ns,
                duration_ns=finished_ns - started_ns,
                project_id=project.id,
                workspace_id=workspace.id,
            )
