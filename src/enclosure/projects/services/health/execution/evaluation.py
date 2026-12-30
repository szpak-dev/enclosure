from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.comparison import ArchitectureComparisonConclusion
from .....shared.contracts.health_storage import HealthScopeRevision, HealthSourceRevision
from ...adapter.outbound.cache_observation_adapter import CacheObservationAdapter
from ...architecture_conformance.evidence.service import ArchitectureEvidenceService
from ...architecture_conformance.service import ArchitectureConformanceService
from ...reports.adapters.architecture import ArchitectureAdapter
from .diagnostics import HealthPhaseDiagnostics
from .model import CompletedHealthExecutionResult, HealthExecutionPhase, HealthExecutionRequest


@injectable
@dataclass(frozen=True)
class HealthWorkerEvaluationService:
    architecture: ArchitectureAdapter
    cache: CacheObservationAdapter
    phases: HealthPhaseDiagnostics
    conformance: ArchitectureConformanceService
    evidence: ArchitectureEvidenceService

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
            evidence = self.evidence.collect(request.source, request.manifest, (observation,))
            comparison = self.conformance.compare(request.manifest, evidence)
            self.phases.finish(phase, item_count=len(comparison.findings))
            phase = self.phases.start(HealthExecutionPhase.MODWIRE_REPORTS)
            reports = self.architecture.observe_reports(request.source, observation).reports
            self.evidence.verify(request.source, evidence)
            if source.scan not in evidence.scans:
                self.architecture.verify_source_identity(request.source, observation.source_digest)
            self.phases.finish(phase, item_count=len(reports))
            healthy = comparison.conclusion == ArchitectureComparisonConclusion.CONFORMS and all(
                not report["violations"] for report in reports if "violations" in report
            )
            return CompletedHealthExecutionResult(
                healthy=healthy,
                reports=reports,
                comparison=comparison,
                evidence=self.evidence.records(evidence, comparison),
                source_revision=HealthSourceRevision(
                    report_digest=source.source_digest,
                    filesystems=tuple(filesystem.revision for filesystem in evidence.filesystems),
                    scopes=tuple(
                        HealthScopeRevision(scope=scope, source_digest=evidence.revisions[scope.key].source_digest)
                        for scope in evidence.scopes
                    ),
                ),
                cache_outcomes=self.cache.read(),
                phase_diagnostics=self.phases.read(),
                detail="",
            )
        finally:
            self.phases.reset(phase_tokens)
            self.cache.reset()
