from pathlib import Path
from shutil import copytree
from urllib.parse import urlsplit

import pytest
from django.core.management import call_command
from django.test import Client, override_settings

from ...fixtures import Facet, Finding, Project, Source


@pytest.mark.django_db
@pytest.mark.health
def test_project_explorer_follows_accepted_design_and_workspace_evidence(project: Project, client: Client) -> None:
    publication = project.activate()
    project_id = project.resolution["project"]["id"]
    client.defaults["HTTP_ACCEPT"] = "application/vnd.siren+json"

    def read(url: str) -> dict:
        response = client.get(urlsplit(url).path)
        assert response.status_code == 200, response.content.decode()
        return response.json()

    detail = read(f"/siren/projects/{project_id}")
    outline_link = next(action for action in detail["actions"] if action["name"] == "get_project_conformance_outline")
    outline = read(outline_link["href"])["properties"]
    assert outline["publication_id"] == publication["id"]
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
    latest = next(action for action in workspace["actions"] if action["name"] == "get_latest_workspace_check")
    assert read(latest["href"])["properties"]["completed"] == result
    with override_settings(PROJECT_HEALTH_CACHE_MAX_BYTES=1):
        reused = read(check_link["href"])["properties"]
    assert reused["revision"] == result["revision"]
    assert reused["checked_at"] >= result["checked_at"]

    findings = next(action for action in workspace["actions"] if action["name"] == "read_architecture_health_findings")
    path = urlsplit(findings["href"]).path
    pin = {"expected_revision": result["revision"], "offset": 0, "limit": 1}
    assert client.get(path, pin).status_code == 200
    project.source(Source.BASELINE)
    assert client.get(path, pin).status_code == 422
    assert read(latest["href"])["properties"]["completed"] == reused
    refreshed = read(check_link["href"])["properties"]
    assert refreshed["revision"] != result["revision"]
    assert not refreshed["notices"]


@pytest.mark.django_db
def test_project_without_accepted_architecture_has_empty_outline(fresh_project: Project) -> None:
    project_id = fresh_project.resolution["project"]["id"]
    outline = fresh_project.api.get(f"/api/projects/{project_id}/conformance-outline")
    assert outline == {"publication_id": None, "manifest_digest": None, "assertions": [], "types": []}


@pytest.mark.django_db
def test_archived_finding_destinations(project: Project, client: Client) -> None:
    publication = project.activate()
    project_id = project.resolution["project"]["id"]
    client.defaults["HTTP_ACCEPT"] = "application/vnd.siren+json"
    detail = client.get(f"/siren/projects/{project_id}").json()
    actions = {action["name"]: urlsplit(action["href"]).path for action in detail["actions"]}
    coordinates = {"publication_id": publication["id"], "unit_key": project.unit["key"]}
    diagram_path = actions["get_accepted_diagram"]
    coverage_path = actions["get_accepted_coverage"]
    project.authoring.apply(
        project.tree, [{"operation": "add_file", "arguments": {"id": "later", "label": "later.txt"}}]
    )
    for diagram in (project.tree, project.classes):
        view = client.get(diagram_path, {**coordinates, "diagram_id": diagram["id"]}).json()["properties"]
        assert view["source"] == diagram["source"]
        assert view["diagram_revision"] == diagram["revision"]
        assert view["diagram_kind"] == diagram["kind"]
    assert client.get(coverage_path, coordinates).status_code == 422
    root = publication["inventory"]["roots"][0]
    coverage = client.get(coverage_path, {**coordinates, "unit_key": root["key"]}).json()["properties"]
    assert coverage == {
        "source_root": root["source_root"],
        **{
            field: publication["inventory"][field]
            for field in ("coverage", "exclusions", "excluded_directories", "file_only")
        },
    }
    assert client.get(diagram_path, {**coordinates, "diagram_id": "absent"}).status_code == 422
    assert client.get(coverage_path, {**coordinates, "unit_key": "absent"}).status_code == 422


@pytest.mark.django_db
@pytest.mark.health
def test_active_workspace_follows_completed_checks(project: Project, tmp_path: Path, client: Client) -> None:
    project.activate()
    listing = f"/api/projects/{project.resolution['project']['id']}/workspaces"
    main = project.resolution["workspace"]["id"]
    path = tmp_path / "second"
    second = project.api.post(listing, {"root": str(path), "architecture_root": str(path)})["id"]

    def active() -> list[str]:
        return [item["id"] for item in project.api.get(listing)["items"] if item["active"]]

    assert active() == []
    project.report()
    assert active() == [main]
    check = f"{listing}/{second}/conformance-result"
    assert project.api.get(f"{check}/latest") == {"completed": None}
    assert client.get(check).status_code >= 400
    assert active() == [main]
    copytree(project.root, path)
    project.api.get(check)
    assert active() == [second]
    project.report()
    assert active() == [main]
    assert project.api.get(f"{check}/latest")["completed"]
    assert active() == [main]
    with override_settings(PROJECT_HEALTH_CACHE_MAX_BYTES=1):
        project.api.get(check)
    assert active() == [second]


@pytest.mark.django_db
@pytest.mark.health
def test_expired_result_requires_a_new_workspace_check(fresh_project: Project) -> None:
    fresh_project.activate()
    project_id = fresh_project.resolution["project"]["id"]
    workspace_id = fresh_project.resolution["workspace"]["id"]
    check = f"/api/projects/{project_id}/workspaces/{workspace_id}/conformance-result"
    with override_settings(PROJECT_HEALTH_CACHE_TTL_SECONDS=0):
        fresh_project.report()
    assert fresh_project.api.get(f"{check}/latest") == {"completed": None}
    checked = fresh_project.api.get(check)
    assert fresh_project.api.get(f"{check}/latest") == {"completed": checked}


@pytest.mark.django_db(transaction=True)
@pytest.mark.health
def test_saved_check_keeps_exact_verified_references_across_upgrade(fresh_project: Project) -> None:
    project = fresh_project
    project.activate()
    project.source(Source.PROPERTY_INTEGER)
    report = project.report()
    expected = []
    receipts = report["comparison"]["receipts"]
    for row in receipts:
        reference = row["assertion_reference"]
        if row["status"] == "verified" and reference not in expected:
            expected.append(reference)
    assert expected and any(row["status"] == "mismatched" for row in receipts)
    path = project.health_url().removesuffix("health-violations") + "conformance-result/latest"
    saved = project.api.get(path)["completed"]
    assert saved["revision"] == report["revision"]
    assert saved["verified"] == expected
    outline_url = f"/api/projects/{project.resolution['project']['id']}/conformance-outline"
    outline = project.api.get(outline_url)
    call_command("migrate", "projects", "0016", verbosity=0, interactive=False)
    call_command("migrate", "projects", verbosity=0, interactive=False)
    assert project.api.get(path)["completed"] == saved
    assert project.api.get(outline_url) == outline
