from http import HTTPStatus
from pathlib import Path
from time import sleep

import pytest
from django.conf import settings
from django.test import override_settings

from ...artifacts_fixture import ArtifactPages, Collection, unavailable_cache
from ...fixtures import Project, Source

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
