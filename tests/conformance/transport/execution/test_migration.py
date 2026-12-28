from http import HTTPStatus
from pathlib import Path
from shutil import copytree

import httpx2
import pytest

from ...artifacts_fixture import ArtifactPages
from ...fixtures import DependencyNames, Documents, Factory, RemoteApi
from ...migration_fixture import MigrationFixture, MigrationTarget
from ...omissions_fixture import OmissionsFixture
from ...server_fixture import Server

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


@pytest.mark.parametrize("target", (MigrationTarget.BEFORE_INVENTORY, MigrationTarget.BEFORE_OMISSIONS))
def test_migration_retires_pages_preserves_contracts_and_recovers(
    server: Server, tmp_path: Path, target: MigrationTarget
) -> None:
    migration = MigrationFixture(server)
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        names = DependencyNames(f"Guidance {target}", target, f"Record {target}", f"Package {target}")
        project = Factory(RemoteApi(client), Documents(), names).project(tmp_path)
        project.inventory["coverage"] = "closed"
        project.inventory["excluded_directories"] = [{"name": "build", "reason": "Generated output."}]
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
    migration.apply(target)
    migration.apply()
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        for path in urls.values():
            rejected = api.get(path, HTTPStatus.UNPROCESSABLE_ENTITY)
            assert rejected["detail"] == "The health result is unavailable; run a new explicit health check."
        assert {path: api.get(path) for path in public_urls} == originals
        assert api.get(project.health_url()) == report
        assert {collection: api.get(path) for collection, path in urls.items()} == original_pages
    migration.apply()
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        assert {collection: api.get(path) for collection, path in urls.items()} == original_pages
        assert {path: api.get(path) for path in public_urls} == originals


def test_upgrade_selects_only_the_last_checked_workspace(server: Server, tmp_path: Path) -> None:
    migration = MigrationFixture(server)
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        names = DependencyNames("Workspace guidance", "workspace", "Workspace record", "Workspace package")
        project = Factory(api, Documents(), names).project(tmp_path / "main")
        project.activate()
        listing = f"/api/projects/{project.resolution['project']['id']}/workspaces"
        other = copytree(project.root, tmp_path / "other")
        second = api.post(listing, {"root": str(other), "architecture_root": str(other)})
        project.report()
        api.get(f"{listing}/{second['id']}/conformance-result")
        unchecked = tmp_path / "unchecked"
        api.post(listing, {"root": str(unchecked), "architecture_root": str(unchecked)})
    migration.apply(MigrationTarget.BEFORE_ACTIVE_WORKSPACE)
    migration.apply()
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        workspaces = RemoteApi(client).get(listing)["items"]
        assert len(workspaces) == 3
        assert [item["id"] for item in workspaces if item["active"]] == [second["id"]]
