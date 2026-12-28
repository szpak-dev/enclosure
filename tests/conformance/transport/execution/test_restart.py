import json
from pathlib import Path

import httpx2
import pytest

from ...fixtures import Documents, Factory, RemoteApi
from ...server_fixture import Server

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_restart_preserves_pinned_contracts(server: Server, tmp_path: Path) -> None:
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        project = Factory(RemoteApi(client), Documents()).project(tmp_path)
        publication = project.activate()
        report = project.report()
        manifest = project.manifest(publication)
        context = project.authoring.context()
        model_url = f"/api/diagrams/universal-models/{context['model']['revision']}"
        context_url = f"/api/diagram-sets/{project.authoring.diagram_set_id}/authoring-model"
        health_url = project.health_url()
        publication_url = f"{project.publications_url()}/{publication['id']}"
        class_url = f"/api/diagrams/{project.classes['id']}"
        model_page = project.api.get(f"{model_url}?limit=257")
        context_page = project.api.get(f"{context_url}/content?expected_revision={context['revision']}&limit=127")
        pages = {
            name: project.api.get(
                health_url.removesuffix("health-violations")
                + f"architecture-health-{name}?expected_revision={report['revision']}&limit=200"
            )
            for name in ("findings", "receipts", "evidence")
        }
    with server.running() as url, httpx2.Client(base_url=url, timeout=30) as client:
        api = RemoteApi(client)
        assert api.get(publication_url) == publication
        assert api.get(publication_url + "/manifest") == manifest
        assert api.get(context_url) == context
        assert api.get(class_url) == project.classes
        for name, page in pages.items():
            assert (
                api.get(
                    health_url.removesuffix("health-violations")
                    + f"architecture-health-{name}?expected_revision={report['revision']}&limit=200"
                )
                == page
            )
        assert api.get(health_url) == report
        for base, first, expected in (
            (model_url + "?", model_page, context["model"]),
            (context_url + f"/content?expected_revision={context['revision']}&", context_page, context),
        ):
            chunks = [first["content"]]
            offset = first["next_offset"]
            while offset < first["total_characters"]:
                page = api.get(f"{base}offset={offset}&limit=4096")
                assert page["revision"] == first["revision"]
                assert page["next_offset"] > offset
                chunks.append(page["content"])
                offset = page["next_offset"]
            assert json.loads("".join(chunks)) == expected
