from http import HTTPStatus

import pytest

from ..artifacts_fixture import ArtifactPages
from ..coverage_fixture import CoverageFixture
from ..fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", tuple(Language))
def test_unrepresented_package_is_visible_and_can_be_reconciled(
    project: Project, factory: Factory, language: Language
) -> None:
    fixture = CoverageFixture(project, factory)
    fixture.add_root("other", "src/example-other", language)
    path = fixture.extra("src/example-other", language)
    project.inventory["coverage"] = "closed"
    accepted = project.activate()
    report = project.report()
    comparison = report["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 2
    assert comparison["unverified_count"] == 0
    assert comparison["scope"]["inventory_counts"] == {
        "observed_files": 2,
        "declared_files": 1,
        "observed_declarations": 2,
        "bound_declarations": 1,
        "file_only_files": 0,
        "excluded_files": 0,
    }
    assert {item["coordinate"]["facet"] for item in comparison["findings"]} == {Facet.FILE, Facet.DECLARATION}
    for finding in comparison["findings"]:
        assert finding["kind"] == Finding.UNEXPECTED
        assert finding["assertion_reference"] == {"kind": "coverage", "unit_key": "other"}
        assert finding["coordinate"]["path"] == path.relative_to(project.root).as_posix()
        assert finding["observed"]["coordinate"] == finding["coordinate"]
    assert {
        item["assertion_reference"]["unit_key"]: item["status"]
        for item in comparison["receipts"]
        if item["assertion_reference"]["kind"] == "coverage"
    } == {"package": "verified", "other": "mismatched"}
    second = factory.unit(
        project.authoring,
        project.authoring.tree(path.name),
        project.authoring.classes(),
        project.unit["correspondence"]["scopes"][1],
    )
    second.update(key="other-view", source_root="src/example-other")
    first = {**project.unit, "authoring": project.authoring.context()}
    replacement = project.publish([second, first])
    assert project.report() == report
    project.accept(replacement)
    recovered = project.report()["comparison"]
    assert recovered["failed_count"] == 0
    assert recovered["scope"]["inventory_counts"]["bound_declarations"] == 2
    assert recovered["scope"]["inventory_counts"]["declared_files"] == 2
    assert recovered["inputs"]["captures"] == comparison["inputs"]["captures"]
    assert all(
        r["status"] == "verified" for r in recovered["receipts"] if r["assertion_reference"]["kind"] == "coverage"
    )
    assert recovered["conclusion"] == (Conclusion.UNVERIFIED if language == Language.RUBY else Conclusion.CONFORMS)
    assert project.manifest(accepted)["inventory"] == accepted["inventory"]


@pytest.mark.parametrize("reverse", (True, False))
def test_matching_sibling_cannot_mask_a_bad_signature_or_multiply_extras(
    project: Project, factory: Factory, reverse: bool
) -> None:
    fixture = CoverageFixture(project, factory)
    second = fixture.sibling(Document.INTEGER_CLASS)
    project.inventory["coverage"] = "closed"
    units = [second, project.unit] if reverse else [project.unit, second]
    project.accept(project.publish(units))
    project.source(Source.SAME_FILE)
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 2
    assert comparison["unverified_count"] == 0
    (unexpected,) = [f for f in comparison["findings"] if f["kind"] == Finding.UNEXPECTED]
    assert unexpected["coordinate"]["owners"] == ["ExampleRecord"]
    (mismatch,) = [f for f in comparison["findings"] if f["kind"] == Finding.MISMATCHED]
    assert mismatch["assertion_reference"]["owner"]["unit_key"] == "sibling"
    assert mismatch["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    assert comparison["scope"]["inventory_counts"] == {
        "observed_files": 1,
        "declared_files": 1,
        "observed_declarations": 2,
        "bound_declarations": 1,
        "file_only_files": 0,
        "excluded_files": 0,
    }
    project.source(Source.PROPERTY_INTEGER)
    changed = project.report()["comparison"]
    (finding,) = changed["findings"]
    assert finding["assertion_reference"]["owner"]["unit_key"] == project.unit["key"]
    assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    assert changed["scope"]["inventory_counts"]["observed_declarations"] == 1
    assert sum(item["assertion_reference"]["kind"] == "coverage" for item in changed["receipts"]) == 1


def test_sibling_files_form_one_inventory_and_extras_appear_once(project: Project, factory: Factory) -> None:
    fixture = CoverageFixture(project, factory)
    sibling = fixture.sibling(Document.CLASS, "sibling.py")
    project.inventory["coverage"] = "closed"
    project.accept(project.publish([project.unit, sibling]))
    missing = project.report()["comparison"]
    assert missing["failed_count"] == 1
    assert [
        (item["kind"], item["coordinate"]["path"]) for item in missing["findings"] if item["kind"] != Finding.UNVERIFIED
    ] == [(Finding.MISSING, "src/example/sibling.py")]
    fixture.extra("src/example/other").rename(project.root / "src/example/sibling.py")
    extra = fixture.extra("src/example/other")
    unexpected = project.report()["comparison"]
    assert unexpected["failed_count"] == 2
    assert {(f["coordinate"]["path"], f["coordinate"]["facet"]) for f in unexpected["findings"]} == {
        ("src/example/other/service.py", Facet.FILE),
        ("src/example/other/service.py", Facet.DECLARATION),
    }
    extra.unlink()
    recovered = project.report()["comparison"]
    assert recovered["conclusion"] == Conclusion.CONFORMS
    assert recovered["scope"]["inventory_counts"]["bound_declarations"] == 2


def test_undeclared_root_drift_invalidates_all_pages_and_restoration_recovers(
    project: Project, factory: Factory
) -> None:
    fixture = CoverageFixture(project, factory)
    fixture.add_root("additional", "src/additional", Language.PYTHON)
    (project.root / "src/additional").mkdir()
    project.inventory["coverage"] = "closed"
    project.activate()
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    before = pages.read()
    path = fixture.extra("src/additional")
    pages.read(HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.report()["comparison"]["failed_count"] == 2
    path.unlink()
    assert pages.read() == before
    assert project.report() == report
