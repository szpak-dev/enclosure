from copy import deepcopy
from http import HTTPStatus
from pathlib import Path

import httpx2
import pytest

from ..artifacts_fixture import ArtifactPages
from ..fixtures import Conclusion, DependencyNames, Documents, Factory, RemoteApi
from ..provider_fixture import ProviderFixture, ProviderVariant
from ..server_fixture import Server

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


@pytest.mark.parametrize("revised", (False, True))
def test_provider_change_invalidates_pages_without_source_changes(
    server: Server, tmp_path: Path, revised: bool
) -> None:
    fixture = ProviderFixture()
    extended = fixture.install(server, tmp_path / "runtime")
    with extended.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        names = (
            DependencyNames(
                "Example revised provider guidance",
                "example-revised-provider",
                "Example revised provider record",
                "Example revised provider package",
            )
            if revised
            else DependencyNames()
        )
        factory = Factory(RemoteApi(client), Documents(), names)
        project = factory.project(tmp_path / "project")
        unit = deepcopy(project.unit)
        scope = unit["correspondence"]["scopes"][0]
        scope["profile"] = fixture.profile()
        unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
        project.accept(project.publish([unit]))
        before = project.report()
        comparison = before["comparison"]
        assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
        assert all(
            receipt["provenance"]["profiles"] == [fixture.profile()]
            for receipt in comparison["receipts"]
            if receipt["provenance"]["profiles"]
        )
        health_url = project.health_url()
        pages = ArtifactPages(project, before["revision"])
        original_pages = pages.read()
        urls = {collection: pages.url(collection) for collection in original_pages}
    changed = fixture.install(server, tmp_path / "revised", variant=ProviderVariant.REVISED) if revised else server
    with changed.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        for path in urls.values():
            rejected = api.get(path, HTTPStatus.UNPROCESSABLE_ENTITY)
            assert "inputs changed" in rejected["detail"]
        after = api.get(health_url)
        comparison = after["comparison"]
        assert after["revision"] != before["revision"]
        assert comparison["inputs"]["captures"] == before["comparison"]["inputs"]["captures"]
        assert comparison["inputs"]["runtime"] != before["comparison"]["inputs"]["runtime"]
        assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
        assert comparison["failed_count"] == 0
        assert any(finding["reason"] == "unsupported_profile" for finding in comparison["findings"])
    with extended.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        assert api.get(health_url) == before
        assert {collection: api.get(path) for collection, path in urls.items()} == original_pages


def test_conflicting_providers_fail_explicitly(server: Server, tmp_path: Path) -> None:
    fixture = ProviderFixture()
    extended = fixture.install(server, tmp_path / "runtime", conflict=True)
    with extended.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        project = Factory(
            RemoteApi(client),
            Documents(),
            DependencyNames(
                "Conflicting provider guidance",
                "conflicting-provider",
                "Conflicting provider record",
                "Conflicting provider package",
            ),
        ).project(tmp_path / "project")
        project.activate()
        rejected = project.api.get(project.health_url(), HTTPStatus.UNPROCESSABLE_ENTITY)
        assert "conflicting profile identity" in rejected["detail"]
