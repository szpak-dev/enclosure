from copy import deepcopy
from http import HTTPStatus

import pytest

from ..artifacts_fixture import ArtifactPages
from ..files_fixture import Files
from ..fixtures import Facet, Finding, Project

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_template_presence_absence_and_excluded_unknown(project: Project) -> None:
    files = Files(project)
    template = files.install()
    unit = files.unit()
    publication = project.publish([unit])
    project.accept(publication)
    report = project.report()
    assert report["comparison"]["findings"] == []
    assert len(report["comparison"]["receipts"]) == 10
    receipt = next(r for r in report["comparison"]["receipts"] if r["coordinate"]["path"] == "templates/example.html")
    assert receipt["status"] == "verified"
    assert receipt["coordinate"]["facet"] == Facet.FILE
    assert receipt["coordinate"]["scope"] == {
        "kind": "FilesystemScope",
        "root": ".",
        "scan_policy": unit["file_scan_policy"],
    }
    pages = ArtifactPages(project, report["revision"])
    pages.read()
    template.unlink()
    pages.read(HTTPStatus.UNPROCESSABLE_ENTITY)
    missing = project.report()["comparison"]
    assert [f["kind"] for f in missing["findings"]] == [Finding.MISSING]
    excluded = deepcopy(unit)
    excluded["file_scan_policy"]["excluded_patterns"] = ["templates/example.html"]
    project.accept(project.publish([excluded]))
    unknown = project.report()["comparison"]
    assert [(f["kind"], f["reason"]) for f in unknown["findings"]] == [(Finding.UNVERIFIED, "incomplete_inventory")]
    files.install()
    project.accept(publication)
    assert project.report()["comparison"]["findings"] == []


def test_overlapping_file_policies_do_not_share_presence(project: Project) -> None:
    files = Files(project)
    files.install()
    included = files.unit()
    excluded = files.unit()
    included["authoring"] = project.authoring.context()
    excluded["key"] = "excluded-templates"
    excluded["file_scan_policy"]["excluded_patterns"] = ["templates/example.html"]
    project.accept(project.publish([included, excluded]))
    report = project.report()
    comparison = report["comparison"]
    receipts = {
        r["assertion_reference"]["unit_key"]: r
        for r in comparison["receipts"]
        if r["coordinate"]["path"] == "templates/example.html"
    }
    assert receipts["templates"]["status"] == "verified"
    assert receipts["excluded-templates"]["status"] == "unverified"
    assert receipts["templates"]["coordinate"]["scope"] != receipts["excluded-templates"]["coordinate"]["scope"]
    assert [(f["kind"], f["reason"]) for f in comparison["findings"]] == [(Finding.UNVERIFIED, "incomplete_inventory")]
    url = project.health_url().removesuffix("health-violations") + "architecture-health-evidence"
    evidence = project.api.get(f"{url}?expected_revision={report['revision']}&limit=200")["items"]
    evidence = [e for e in evidence if e["reference"]["coordinate"]["path"] == "templates/example.html"]
    assert len(evidence) == 1
    assert evidence[0]["reference"] == receipts["templates"]["provenance"]["source_evidence"][0]
    assert evidence[0]["payload"]["path"] == "templates/example.html"


def test_pruning_alone_invalidates_stored_file_proof(project: Project) -> None:
    files = Files(project)
    files.install()
    unit = files.unit()
    unit["file_scan_policy"]["follow_symlinks"] = True
    project.accept(project.publish([unit]))
    before = project.report()
    assert before["comparison"]["findings"] == []
    pages = ArtifactPages(project, before["revision"])
    expected = pages.read()
    loop = files.root / "loop"
    loop.symlink_to(files.root, target_is_directory=True)
    try:
        for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
            assert "Conformance files changed" in rejected["detail"]
        after = project.report()
        assert after["comparison"]["inputs"]["captures"] == before["comparison"]["inputs"]["captures"]
        assert after["comparison"]["inputs"]["filesystem_digest"] != before["comparison"]["inputs"]["filesystem_digest"]
        assert after["comparison"]["findings"] == []
        assert all(
            r["status"] == "verified" for r in after["comparison"]["receipts"] if r["coordinate"]["facet"] == Facet.FILE
        )
    finally:
        loop.unlink()
    assert pages.read() == expected


def test_template_content_change_invalidates_pages(project: Project) -> None:
    files = Files(project)
    template = files.install()
    project.accept(project.publish([files.unit()]))
    before = project.report()
    pages = ArtifactPages(project, before["revision"])
    expected = pages.read()
    template.write_text("<p>Changed template</p>\n", encoding="utf-8")
    for rejected in pages.read(HTTPStatus.UNPROCESSABLE_ENTITY).values():
        assert "Conformance files changed" in rejected["detail"]
    after = project.report()
    assert after["comparison"]["findings"] == []
    assert after["comparison"]["inputs"]["captures"] == before["comparison"]["inputs"]["captures"]
    assert after["revision"] != before["revision"]
    files.install()
    assert pages.read() == expected
