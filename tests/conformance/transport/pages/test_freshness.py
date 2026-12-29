from http import HTTPStatus

import pytest
from django.test import Client, override_settings

from tests.guidance_reviews import approve_guidance

from ...artifacts_fixture import ArtifactPages, Collection, missing_directory
from ...fixtures import Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_scope_freshness_includes_report_exclusions(project: Project) -> None:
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
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    pages.read()
    project.source(Source.PROPERTY_INTEGER)
    for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "Conformance source changed" in rejected["detail"]


def test_runtime_version_change_invalidates_pages(project: Project) -> None:
    project.activate()
    before = project.report()
    pages = ArtifactPages(project, before["revision"])
    with override_settings(RELEASE_VERSION="example-next-release"):
        for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
            assert "inputs changed" in rejected["detail"]
        after = project.report()
        assert after["revision"] != before["revision"]
        ArtifactPages(project, after["revision"]).read()


def test_missing_source_root_returns_domain_failure(project: Project) -> None:
    project.activate()
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    expected = pages.read()
    with missing_directory(project.root):
        for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
            assert "source could not be observed" in rejected["detail"]
    assert pages.read() == expected


def test_page_revision_cannot_cross_workspace(project: Project) -> None:
    project.activate()
    before = project.report()
    pages = ArtifactPages(project, before["revision"])
    workspace = project.resolution["workspace"]["id"]
    for collection in Collection:
        project.api.get(
            pages.url(collection).replace(workspace, "example-other-workspace"), HTTPStatus.UNPROCESSABLE_ENTITY
        )
    pages.read()


def test_guidance_change_invalidates_pages(project: Project, admin_client: Client) -> None:
    project.activate()
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    project_id = project.resolution["project"]["id"]
    binding = project.api.get(f"/api/projects/{project_id}/operating-contract-binding")
    reference = next(item for item in binding["effective_revision"]["references"] if item["kind"] == "guidance")
    record = project.api.get(f"/api/records/{reference['id']}")
    url = f"/api/records/{record['id']}"
    replacement = {
        "title": record["title"],
        "expected_revision": record["revision"],
        "category_id": record["category"]["id"],
        "tag_ids": [tag["id"] for tag in record["tags"]],
        "content": {**record["content"], "summary": "Example revised guidance"},
        "resources": [],
    }
    preview = project.api.post(url + "/update-preview", replacement, HTTPStatus.OK)
    approve_guidance(admin_client, preview["receipt"])
    project.api.put(url, {**replacement, "receipt": preview["receipt"]})
    for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "inputs changed" in rejected["detail"]
    after = project.report()
    assert after["revision"] != report["revision"]
    ArtifactPages(project, after["revision"]).read()
