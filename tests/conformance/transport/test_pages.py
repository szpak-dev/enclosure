import json
from http import HTTPStatus
from pathlib import Path

import pytest

from ..fixtures import Document, Facet, Factory, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("collection", ("findings", "receipts", "evidence"))
def test_pages_resume_and_reject_stale_source(project: Project, collection: str) -> None:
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


@pytest.mark.parametrize("collection", ("findings", "receipts", "evidence"))
def test_pages_cross_collection_limit(factory: Factory, tmp_path: Path, collection: str) -> None:
    project = factory.project(tmp_path, document=Document.MANY_PROPERTIES_CLASS, source=Source.MANY_MISMATCHES)
    project.activate()
    report = project.report()
    url = project.health_url().removesuffix("health-violations") + f"architecture-health-{collection}"
    query = f"expected_revision={report['revision']}"
    recovered = []
    for limit in (199, 200):
        items = []
        offset = 0
        while True:
            page = project.api.get(f"{url}?{query}&offset={offset}&limit={limit}")
            assert page["total"] > 200
            assert page["offset"] == offset
            assert len(page["items"]) <= limit
            assert page["next_offset"] == offset + len(page["items"])
            assert project.api.get(f"{url}?{query}&offset={offset}&limit={limit}") == page
            items.extend(page["items"])
            offset = page["next_offset"]
            if not page["has_more"]:
                break
            assert offset < page["total"]
            assert page["items"]
        assert len(items) == page["total"]
        assert len({json.dumps(item, sort_keys=True) for item in items}) == len(items)
        recovered.append(items)
        final = project.api.get(f"{url}?{query}&offset={offset}&limit={limit}")
        assert final["items"] == []
        assert final["has_more"] is False
        assert final["next_offset"] == offset
        project.api.get(f"{url}?{query}&offset={offset + 1}&limit={limit}", HTTPStatus.UNPROCESSABLE_ENTITY)
    assert recovered[0] == recovered[1]
    project.source(Source.MANY_PROPERTIES)
    restored = project.report()["comparison"]
    assert restored["findings"] == []
    assert len(restored["receipts"]) == 404
    assert all(item["status"] == "verified" for item in restored["receipts"])
    if collection != "evidence":
        assert recovered[0] == report["comparison"][collection]
        names = {
            item["coordinate"]["member"]["name"]
            for item in recovered[0]
            if item["coordinate"]["facet"] == Facet.PROPERTY_TYPE
        }
        assert names == {f"example_value_{index:03d}" for index in range(201)}


@pytest.mark.parametrize("collection", ("findings", "receipts", "evidence"))
def test_acceptance_change_invalidates_page_pin(project: Project, factory: Factory, collection: str) -> None:
    project.activate()
    before = project.report()
    url = project.health_url().removesuffix("health-violations") + f"architecture-health-{collection}"
    first = project.api.get(f"{url}?expected_revision={before['revision']}&limit=1")
    tree = project.authoring.tree("service.py")
    classes = project.authoring.classes(Document.INTEGER_CLASS)
    replacement = factory.unit(project.authoring, tree, classes, factory.scope(Language.PYTHON))
    project.accept(project.publish([replacement]))
    project.api.get(
        f"{url}?expected_revision={before['revision']}&offset={first['next_offset']}&limit=1",
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    after = project.report()
    assert after["comparison"]["inputs"]["captures"] == before["comparison"]["inputs"]["captures"]
    assert after["revision"] != before["revision"]
    current = project.api.get(f"{url}?expected_revision={after['revision']}&limit=200")
    assert current["revision"] == after["revision"]
    assert current["items"]
    if collection != "evidence":
        assert current["items"] == after["comparison"][collection]
