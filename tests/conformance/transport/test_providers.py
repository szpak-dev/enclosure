from copy import deepcopy
from http import HTTPStatus
from pathlib import Path

import httpx2
import pytest

from ..fixtures import Conclusion, DependencyNames, Documents, Factory, RemoteApi, Source
from ..provider_fixture import ProviderFixture
from ..server_fixture import Server

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_extra_provider_is_discovered_without_catalogue_registration(server: Server, tmp_path: Path) -> None:
    fixture = ProviderFixture()
    extended = fixture.install(server, tmp_path / "runtime")
    with extended.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        factory = Factory(RemoteApi(client), Documents())
        project = factory.project(tmp_path / "project")
        unit = deepcopy(project.unit)
        scope = unit["correspondence"]["scopes"][0]
        scope["profile"] = fixture.profile()
        unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
        project.accept(project.publish([unit]))
        comparison = project.report()["comparison"]
        assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
        assert all(
            receipt["provenance"]["profiles"] == [fixture.profile()]
            for receipt in comparison["receipts"]
            if receipt["provenance"]["profiles"]
        )
        health_url = project.health_url()
        project.source(Source.PROPERTY_INTEGER)
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        comparison = RemoteApi(client).get(health_url)["comparison"]
        assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
        assert comparison["failed_count"] == 0
        assert any(finding["reason"] == "unsupported_profile" for finding in comparison["findings"])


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
