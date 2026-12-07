from http import HTTPStatus
from pathlib import Path
from time import sleep

import pytest
from django.conf import settings
from django.test import override_settings

from ..artifacts_fixture import ArtifactPages, Collection, missing_directory, unavailable_cache
from ..fixtures import Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_pages_do_not_run_analysis(project: Project) -> None:
    project.activate()
    project.source(Source.PROPERTY_INTEGER)
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    before = pages.read()
    with unavailable_cache(Path(settings.MODWIRE_CACHE_DIRECTORY)):
        assert pages.read() == before
        rejected = project.api.get(project.health_url(), HTTPStatus.UNPROCESSABLE_ENTITY)
        assert "cache" in rejected["detail"]
        assert pages.read() == before
    assert project.report() == report


def test_unknown_revision_cannot_trigger_health(project: Project) -> None:
    project.activate()
    pages = ArtifactPages(project, "example-unpublished-revision")
    for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "unavailable" in rejected["detail"]
    report = project.report()
    pages.read(HTTPStatus.UNPROCESSABLE_ENTITY)
    ArtifactPages(project, report["revision"]).read()


def test_expired_result_requires_explicit_check(project: Project) -> None:
    project.activate()
    with override_settings(PROJECT_HEALTH_CACHE_TTL_SECONDS=1):
        report = project.report()
    pages = ArtifactPages(project, report["revision"])
    sleep(1.05)
    for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "expired" in rejected["detail"]
    assert project.report() == report
    pages.read()


def test_rejected_publication_preserves_previous_result(project: Project) -> None:
    project.activate()
    before = project.report()
    pages = ArtifactPages(project, before["revision"])
    expected = pages.read()
    project.source(Source.PROPERTY_INTEGER)
    with override_settings(PROJECT_HEALTH_CACHE_MAX_BYTES=1):
        rejected = project.api.get(project.health_url(), HTTPStatus.UNPROCESSABLE_ENTITY)
        assert "storage budget" in rejected["detail"]
    project.source(Source.BASELINE)
    assert pages.read() == expected


def test_source_restoration_recovers_exact_stored_revision(project: Project) -> None:
    project.activate()
    before = project.report()
    pages = ArtifactPages(project, before["revision"])
    expected = pages.read()
    project.source(Source.PROPERTY_INTEGER)
    for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "source changed" in rejected["detail"]
    project.source(Source.BASELINE)
    with unavailable_cache(Path(settings.MODWIRE_CACHE_DIRECTORY)):
        assert pages.read() == expected


def test_generic_pages_use_bounded_default(project: Project) -> None:
    project.activate()
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    for collection in (Collection.FAILURES, Collection.ADVISORIES):
        page = project.api.get(pages.url(collection, limit=0))
        assert page["limit"] == 50
        assert page["items"] == report[collection]
        project.api.get(pages.url(collection, limit=201), HTTPStatus.UNPROCESSABLE_ENTITY)


def test_budget_evicts_complete_old_revision(project: Project) -> None:
    project.activate()
    with override_settings(PROJECT_HEALTH_CACHE_MAX_BYTES=65536):
        before = project.report()
        project.source(Source.PROPERTY_INTEGER)
        after = project.report()
    current = ArtifactPages(project, after["revision"])
    expected = current.read()
    project.source(Source.BASELINE)
    old = ArtifactPages(project, before["revision"])
    for rejected in old.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "unavailable" in rejected["detail"]
    project.source(Source.PROPERTY_INTEGER)
    assert current.read() == expected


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


def test_guidance_change_invalidates_pages(project: Project) -> None:
    project.activate()
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    project_id = project.resolution["project"]["id"]
    binding = project.api.get(f"/api/projects/{project_id}/operating-contract-binding")
    reference = next(item for item in binding["effective_revision"]["references"] if item["kind"] == "guidance")
    record = project.api.get(f"/api/records/{reference['id']}")
    project.api.put(
        f"/api/records/{record['id']}",
        {
            "title": record["title"],
            "category_id": record["category"]["id"],
            "tag_ids": [tag["id"] for tag in record["tags"]],
            "content": {**record["content"], "summary": "Example revised guidance"},
            "resources": [],
        },
    )
    for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "inputs changed" in rejected["detail"]
    after = project.report()
    assert after["revision"] != report["revision"]
    ArtifactPages(project, after["revision"]).read()
