from http import HTTPStatus
from pathlib import Path

import httpx2
import pytest

from ...drift_fixture import GrowingSource
from ...fixtures import Documents, Factory, Language, RemoteApi, Source

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_report_excluded_source_drift_is_rejected(public_server: str, tmp_path: Path) -> None:
    with httpx2.Client(base_url=public_server, timeout=30) as client:
        project = Factory(RemoteApi(client), Documents()).project(tmp_path)
        current = project.api.get(f"/api/projects/{project.resolution['project']['id']}")
        project.api.put(
            f"/api/projects/{current['id']}",
            {
                "title": current["title"],
                "stack": {
                    "language": current["language_id"],
                    "language_version": current["language_version"],
                    "package_manager": current["package_manager_id"],
                },
                "boundaries_yaml": "excluded_patterns: ['src/example']",
                "shape_yaml": "shape: {realms: [{name: example, match: '*', shape: {}}]}",
                "scaffolding_id": current["scaffolding_id"],
            },
        )
        project.activate()
        before = project.report()
        growing = GrowingSource(project.documents.source(Language.PYTHON, Source.BASELINE), tmp_path / "src/example")
        with growing.active():
            rejected = client.get(project.health_url())
        assert rejected.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, rejected.text
        assert rejected.json() == {"detail": "Project source changed during health evaluation."}
        assert project.report() == before
