from urllib.parse import urlsplit

import pytest
from django.test import Client

from ..fixtures import Facet, Finding, Project, Source


@pytest.mark.django_db
@pytest.mark.health
def test_project_explorer_follows_accepted_design_and_workspace_evidence(project: Project, client: Client) -> None:
    project.accept(project.publish([project.unit]))
    project_id = project.resolution["project"]["id"]
    client.defaults["HTTP_ACCEPT"] = "application/vnd.siren+json"

    def read(url: str) -> dict:
        response = client.get(urlsplit(url).path)
        assert response.status_code == 200, response.content.decode()
        return response.json()

    detail = read(f"/siren/projects/{project_id}")
    outline_link = next(action for action in detail["actions"] if action["name"] == "get_project_conformance_outline")
    outline = read(outline_link["href"])["properties"]
    assert {row["assertion"]["kind"] for row in outline["assertions"]} == {"file", "class", "property", "method"}
    assert {row["language"] for row in outline["assertions"]} == {None, "python"}
    project.source(Source.PROPERTY_INTEGER)
    bindings_link = next(link for link in detail["links"] if link["title"] == "WorkspaceBinding")
    bindings = read(bindings_link["href"])
    workspace = read(next(link["href"] for link in bindings["entities"][0]["links"] if "item" in link["rel"]))
    check_link = next(action for action in workspace["actions"] if action["name"] == "check_workspace_conformance")
    result = read(check_link["href"])["properties"]
    assert result["manifest_digest"] == outline["manifest_digest"]
    (notice,) = result["notices"]
    assert notice["kind"] == Finding.MISMATCHED
    assert notice["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    (difference,) = notice["differences"]
    assert difference["expected"] != difference["observed"]
    assert result["verified"]


@pytest.mark.django_db
def test_project_without_accepted_architecture_has_empty_outline(fresh_project: Project) -> None:
    project_id = fresh_project.resolution["project"]["id"]
    outline = fresh_project.api.get(f"/api/projects/{project_id}/conformance-outline")
    assert outline == {"manifest_digest": None, "assertions": [], "types": []}
