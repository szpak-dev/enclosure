from http import HTTPStatus

import pytest

from .fixtures import Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("collection", ("findings", "receipts", "evidence"))
def test_bounded_pages_resume_exactly_and_reject_stale_source(project: Project, collection: str) -> None:
    project.activate()
    project.source(Source.PROPERTY_INTEGER)
    report = project.report()
    url = project.health_url().removesuffix("health-violations") + f"architecture-health-{collection}"
    query = f"expected_revision={report['revision']}"
    complete = project.api.get(f"{url}?{query}&offset=0&limit=200")
    items = []
    offset = 0
    while True:
        page = project.api.get(f"{url}?{query}&offset={offset}&limit=1")
        assert page["revision"] == report["revision"]
        assert page["total"] == complete["total"]
        assert page["offset"] == offset
        assert len(page["items"]) <= 1
        assert project.api.get(f"{url}?{query}&offset={offset}&limit=1") == page
        items.extend(page["items"])
        offset = page["next_offset"]
        if not page["has_more"]:
            break
    assert items == complete["items"]
    assert offset == complete["total"]
    if collection in ("findings", "receipts"):
        assert items == report["comparison"][collection]
    for bounds in ("offset=-1&limit=1", "offset=0&limit=0", "offset=999999&limit=1", "offset=0&limit=201"):
        project.api.get(f"{url}?{query}&{bounds}", HTTPStatus.UNPROCESSABLE_ENTITY)
    project.source(Source.BASELINE)
    project.api.get(f"{url}?{query}&offset=0&limit=1", HTTPStatus.UNPROCESSABLE_ENTITY)
    current = project.report()
    recovered = project.api.get(f"{url}?expected_revision={current['revision']}&offset=0&limit=200")
    assert recovered["revision"] == current["revision"]


def test_empty_finding_page_has_consistent_continuation_metadata(project: Project) -> None:
    project.activate()
    report = project.report()
    url = project.health_url().removesuffix("health-violations") + "architecture-health-findings"
    page = project.api.get(f"{url}?expected_revision={report['revision']}&offset=0&limit=10")
    assert page == {
        "revision": report["revision"],
        "offset": 0,
        "limit": 10,
        "total": 0,
        "items": [],
        "has_more": False,
        "next_offset": 0,
    }
