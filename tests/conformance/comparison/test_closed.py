from copy import deepcopy
from pathlib import Path
from shutil import copyfile

import pytest

from ..coverage_fixture import CoverageFixture
from ..fixtures import Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", tuple(Language))
def test_unscanned_file_cannot_verify_closed_coverage(factory: Factory, tmp_path: Path, language: Language) -> None:
    project = factory.project(tmp_path, language)
    fixture = CoverageFixture(project, factory)
    unit = fixture.closed()
    scope = unit["correspondence"]["scopes"][0]
    path = project.documents.source(language, Source.BASELINE).name.removesuffix(".fixture")
    scope["scan_policy"]["excluded_patterns"].append(path)
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    coverage = next(item for item in comparison["receipts"] if item["assertion_reference"]["kind"] == "coverage")
    assert coverage["status"] == "unverified", comparison
    finding = next(
        item
        for item in comparison["findings"]
        if item["assertion_reference"]["kind"] == "coverage" and item["reason"] == "incomplete_inventory"
    )
    assert finding["coordinate"]["path"] == f"src/example/{path}"
    assert finding["detail"]
    assert any(item["coordinate"]["facet"] == Facet.FILE for item in finding["observations"])
    project.accept(project.publish([fixture.closed()]))
    recovered = project.report()["comparison"]
    assert (
        next(item for item in recovered["receipts"] if item["assertion_reference"]["kind"] == "coverage")["status"]
        == "verified"
    )


@pytest.mark.parametrize("language", tuple(Language))
@pytest.mark.parametrize("root", ("src/example", "src"))
def test_overlap_keeps_one_physical_class(factory: Factory, tmp_path: Path, language: Language, root: str) -> None:
    project = factory.project(tmp_path, language)
    unit = CoverageFixture(project, factory).overlapping(root)
    project.accept(project.publish([unit]))
    before = project.report()
    comparison = before["comparison"]
    assert comparison["failed_count"] == 0, comparison["findings"]
    coverage = next(item for item in comparison["receipts"] if item["assertion_reference"]["kind"] == "coverage")
    assert coverage["status"] == "verified", comparison["findings"]
    assert {item["scope_key"] for item in comparison["inputs"]["captures"]} == {language, "example-overlap"}
    source = project.documents.source(language, Source.BASELINE)
    extra = project.root / "src/example" / ("example-other" + Path(source.name.removesuffix(".fixture")).suffix)
    copyfile(source, extra)
    changed = project.report()["comparison"]
    unexpected = [item for item in changed["findings"] if item["kind"] == Finding.UNEXPECTED]
    declarations = [item for item in unexpected if item["coordinate"]["facet"] == Facet.DECLARATION]
    assert len(declarations) == 1, unexpected
    assert declarations[0]["coordinate"]["path"] == extra.relative_to(project.root).as_posix()
    assert len(declarations[0]["provenance"]["source_evidence"]) == 2
    extra.unlink()
    assert project.report() == before


def test_ambiguous_class_is_unverified_not_unexpected(project: Project, factory: Factory) -> None:
    project.source(Source.AMBIGUOUS_CLASS)
    project.accept(project.publish([CoverageFixture(project, factory).overlapping("src")]))
    comparison = project.report()["comparison"]
    assert not any(item["kind"] == Finding.UNEXPECTED for item in comparison["findings"]), comparison["findings"]
    assert (
        next(item for item in comparison["receipts"] if item["assertion_reference"]["kind"] == "coverage")["status"]
        == "unverified"
    )
    project.source(Source.BASELINE)
    assert project.report()["comparison"]["failed_count"] == 0


def test_repeated_views_share_coverage_but_keep_member_checks(project: Project, factory: Factory) -> None:
    second = project.authoring.classes()
    unit = CoverageFixture(project, factory).overlapping("src")
    unit["diagrams"].append(
        {"diagram_id": second["id"], "expected_revision": second["revision"], "kind": "classDiagram"}
    )
    unit["placements"].append({**deepcopy(unit["placements"][0]), "class_diagram_id": second["id"]})
    unit["authoring"] = project.authoring.context()
    project.accept(project.publish([unit]))
    project.source(Source.PROPERTY_INTEGER)
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 2
    assert {item["assertion_reference"]["owner"]["diagram_id"] for item in comparison["findings"]} == {
        project.classes["id"],
        second["id"],
    }
    assert (
        next(item for item in comparison["receipts"] if item["assertion_reference"]["kind"] == "coverage")["status"]
        == "verified"
    )
