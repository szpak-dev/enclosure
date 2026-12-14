from http import HTTPStatus
from pathlib import Path

import httpx2
import pytest

from ..artifacts_fixture import ArtifactPages
from ..fixtures import Documents, Factory, RemoteApi
from ..migration_fixture import MigrationFixture, MigrationTarget
from ..omissions_fixture import OmissionsFixture
from ..server_fixture import Server

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_migration_retires_pages_preserves_contracts_and_recovers(server: Server, tmp_path: Path) -> None:
    migration = MigrationFixture(server)
    migration.apply(MigrationTarget.BEFORE)
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        project = Factory(RemoteApi(client), Documents()).project(tmp_path)
        publication = project.publish([OmissionsFixture(project).unit("Example retained migration reason.")])
        project.accept(publication)
        report = project.report()
        pages = ArtifactPages(project, report["revision"])
        original_pages = pages.read()
        urls = {collection: pages.url(collection) for collection in original_pages}
        public_urls = (
            f"{project.publications_url()}/{publication['id']}",
            f"{project.publications_url()}/{publication['id']}/manifest",
            f"/api/diagrams/{project.classes['id']}",
            f"/api/diagrams/{project.tree['id']}",
            f"/api/diagram-sets/{project.authoring.diagram_set_id}/authoring-model",
            f"/api/projects/{project.resolution['project']['id']}/operating-contract-binding",
        )
        originals = {path: project.api.get(path) for path in public_urls}
    migration.apply(MigrationTarget.CURRENT)
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        for path in urls.values():
            rejected = api.get(path, HTTPStatus.UNPROCESSABLE_ENTITY)
            assert rejected["detail"] == "The health result is unavailable; run a new explicit health check."
        assert {path: api.get(path) for path in public_urls} == originals
        assert api.get(project.health_url()) == report
        assert {collection: api.get(path) for collection, path in urls.items()} == original_pages
    migration.apply(MigrationTarget.CURRENT)
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        assert {collection: api.get(path) for collection, path in urls.items()} == original_pages
        assert {path: api.get(path) for path in public_urls} == originals
