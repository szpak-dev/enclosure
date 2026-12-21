from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.architecture import (
    ArchitectureContractPublication,
    ArchitectureContractUnitInput,
    ArchitectureInventory,
)
from ....shared.contracts.evidence import ArchitectureEvidencePage
from ....shared.contracts.explorer import WorkspaceConformanceResult
from ....shared.contracts.health import HealthFindingKind, HealthFindingPage, ProjectHealthReport
from ....shared.contracts.health_storage import HealthArtifactCollection, HealthArtifactLimit
from ....shared.contracts.manifest import ArchitectureContractManifest
from ....shared.contracts.reporting import ArchitectureFindingPage, ArchitectureOmissionPage, ArchitectureReceiptPage
from ...errors import HealthArtifactStale, HealthArtifactUnavailable
from ..architecture_contracts.service import ArchitectureContractsService
from ..architecture_manifests.service import ArchitectureManifestService
from ..health.artifacts.explorer import WorkspaceCheckReader
from ..health.artifacts.freshness import HealthFreshnessService
from ..health.artifacts.service import HealthArtifactService
from ..health.service import ProjectHealthService
from ..registry.service import RegistryService
from ..reports.architecture.service import ArchitectureHealthReportService


@injectable
@dataclass(frozen=True)
class ArchitectureConformanceApplicationService:
    checks: WorkspaceCheckReader
    registry: RegistryService
    architecture_contracts: ArchitectureContractsService
    architecture_manifests: ArchitectureManifestService
    health: ProjectHealthService
    architecture_health_reports: ArchitectureHealthReportService
    artifacts: HealthArtifactService
    freshness: HealthFreshnessService

    def publish_project_architecture_contract(
        self, project_id: str, inventory: ArchitectureInventory, units: tuple[ArchitectureContractUnitInput, ...]
    ) -> ArchitectureContractPublication:
        self.registry.get(project_id)
        return self.architecture_contracts.publish(project_id, inventory, units)

    def get_project_architecture_contract(
        self, project_id: str, publication_id: str
    ) -> ArchitectureContractPublication:
        self.registry.get(project_id)
        return self.architecture_contracts.get(project_id, publication_id)

    def compile_project_architecture_manifest(
        self, project_id: str, publication_id: str
    ) -> ArchitectureContractManifest:
        self.registry.get(project_id)
        return self.architecture_manifests.compile(project_id, publication_id)

    def check_health(self, project_id: str, workspace_id: str) -> ProjectHealthReport:
        inputs = self.freshness.capture(project_id, workspace_id)
        return self.artifacts.publish(self.health.check(inputs))

    def workspace_conformance(self, project_id: str, workspace_id: str) -> WorkspaceConformanceResult:
        saved = self.checks.latest(project_id, workspace_id)
        if saved is not None:
            try:
                checked_at = self.artifacts.confirm(project_id, workspace_id, saved.revision)
                return saved.model_copy(update={"checked_at": checked_at})
            except (HealthArtifactStale, HealthArtifactUnavailable):
                pass
        report = self.check_health(project_id, workspace_id)
        checked = self.checks.latest(project_id, workspace_id, report.revision)
        if checked is None:
            raise HealthArtifactUnavailable("The completed check is no longer available.")
        return checked

    def read_architecture_health_findings(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureFindingPage:
        return self.architecture_health_reports.read_findings(
            self.artifacts.read(
                project_id, workspace_id, expected_revision, HealthArtifactCollection.FINDINGS, offset, limit
            )
        )

    def read_architecture_health_receipts(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureReceiptPage:
        return self.architecture_health_reports.read_receipts(
            self.artifacts.read(
                project_id, workspace_id, expected_revision, HealthArtifactCollection.RECEIPTS, offset, limit
            )
        )

    def read_architecture_health_evidence(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureEvidencePage:
        return self.architecture_health_reports.read_evidence(
            self.artifacts.read(
                project_id, workspace_id, expected_revision, HealthArtifactCollection.EVIDENCE, offset, limit
            )
        )

    def read_architecture_health_omissions(
        self, project_id: str, workspace_id: str, expected_revision: str, offset: int, limit: int
    ) -> ArchitectureOmissionPage:
        return self.architecture_health_reports.read_omissions(
            self.artifacts.read(
                project_id, workspace_id, expected_revision, HealthArtifactCollection.OMISSIONS, offset, limit
            )
        )

    def read_health_findings(
        self,
        project_id: str,
        workspace_id: str,
        kind: HealthFindingKind,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> HealthFindingPage:
        collection = (
            HealthArtifactCollection.FAILURES
            if kind == HealthFindingKind.FAILURE
            else HealthArtifactCollection.ADVISORIES
        )
        return self.architecture_health_reports.read_health_findings(
            self.artifacts.read(
                project_id,
                workspace_id,
                expected_revision,
                collection,
                offset,
                HealthArtifactLimit.PAGE_DEFAULT if limit == 0 else limit,
            ),
            kind,
        )
