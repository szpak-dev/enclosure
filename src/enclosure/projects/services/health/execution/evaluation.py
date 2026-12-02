from dataclasses import dataclass

from wireup import injectable

from enclosure.diagnostics.services import CacheDiagnosticsContext

from ...architecture_conformance.service import ArchitectureConformanceService
from ...architecture_manifests.comparison.model import ArchitectureComparisonConclusion
from ...reports.adapters.architecture import ArchitectureAdapter
from .diagnostics import HealthPhaseDiagnostics
from .model import CompletedHealthExecutionResult, HealthExecutionPhase, HealthExecutionRequest


@injectable
@dataclass(frozen=True)
class HealthWorkerEvaluationService:
    architecture: ArchitectureAdapter
    cache: CacheDiagnosticsContext
    phases: HealthPhaseDiagnostics
    conformance: ArchitectureConformanceService

    def evaluate(self, request: HealthExecutionRequest) -> CompletedHealthExecutionResult:
        self.cache.begin()
        phase_tokens = self.phases.begin()
        try:
            phase = self.phases.start(HealthExecutionPhase.SOURCE_INVENTORY)
            source = self.architecture.observe_source(request.source)
            self.phases.finish(phase, item_count=len(source.observation.entries))
            phase = self.phases.start(HealthExecutionPhase.MODWIRE_CODE_MAP)
            observation = self.architecture.code_map(request.source, source)
            self.phases.finish(phase, item_count=len(observation.code_map.code_map.extraction.files))
            phase = self.phases.start(HealthExecutionPhase.ARCHITECTURE_CONFORMANCE)
            comparison = self.conformance.compare(request.manifest, observation)
            self.phases.finish(phase, item_count=len(comparison.findings))
            phase = self.phases.start(HealthExecutionPhase.MODWIRE_REPORTS)
            reports = self.architecture.observe_reports(request.source, observation).reports
            self.architecture.verify_source_identity(request.source, comparison.source_digest)
            self.phases.finish(phase, item_count=len(reports))
            healthy = comparison.conclusion == ArchitectureComparisonConclusion.CONFORMS and all(
                not report["violations"] for report in reports if "violations" in report
            )
            return CompletedHealthExecutionResult(
                healthy=healthy,
                reports=reports,
                comparison=comparison,
                cache_outcomes=self.cache.read(),
                phase_diagnostics=self.phases.read(),
                detail="",
            )
        finally:
            self.phases.reset(phase_tokens)
            self.cache.reset()
