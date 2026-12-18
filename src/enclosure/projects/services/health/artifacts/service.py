import json
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from wireup import injectable

from .....shared.contracts.health import ProjectHealthReport
from .....shared.contracts.health_storage import HealthArtifactCollection
from ....errors import HealthArtifactStale
from .freshness import HealthFreshnessService
from .model import HealthArtifact, StoredHealthArtifact, StoredHealthPage
from .repository import HealthArtifactRepository


@injectable
@dataclass(frozen=True)
class HealthArtifactService:
    repository: HealthArtifactRepository
    freshness: HealthFreshnessService

    def publish(self, artifact: HealthArtifact) -> ProjectHealthReport:
        if artifact.report.comparison.inputs.runtime != artifact.evaluation.conformance_runtime:
            raise HealthArtifactStale("Conformance worker runtime differs from the captured health inputs.")
        self.freshness.assert_current(artifact)
        revision = sha256(
            json.dumps(
                {
                    "evaluation": artifact.evaluation.model_dump_json(),
                    "source_revision": artifact.source_revision.model_dump_json(),
                    "report": artifact.report.model_dump(mode="json", exclude={"revision"}),
                },
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode()
        ).hexdigest()
        report = artifact.report.model_copy(update={"revision": revision})
        self.repository.publish(artifact.model_copy(update={"report": report}))
        return report

    def _current(self, project_id: str, workspace_id: str, revision: str) -> StoredHealthArtifact:
        artifact = self.repository.get(project_id, workspace_id, revision)
        self.freshness.assert_current(artifact)
        return artifact

    def confirm(self, project_id: str, workspace_id: str, revision: str) -> datetime:
        return self.repository.confirm(self._current(project_id, workspace_id, revision))

    def read(
        self,
        project_id: str,
        workspace_id: str,
        revision: str,
        collection: HealthArtifactCollection,
        offset: int,
        limit: int,
    ) -> StoredHealthPage:
        return self.repository.read(self._current(project_id, workspace_id, revision), collection, offset, limit)
