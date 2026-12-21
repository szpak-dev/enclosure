from http import HTTPStatus

import pytest

from ..artifacts_fixture import ArtifactPages
from ..coverage_fixture import CoverageFixture
from ..files_fixture import Files
from ..fixtures import Conclusion, Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_asset_rule_only_discharges_the_exact_declaration_check(project: Project) -> None:
    files = Files(project)
    template = files.install()
    unit = files.unit()
    project.inventory["coverage"] = "closed"
    project.accept(project.publish([unit]))
    unknown = project.report()["comparison"]
    assert unknown["conclusion"] == Conclusion.UNVERIFIED
    (finding,) = unknown["findings"]
    assert finding["reason"] == "incomplete_inventory"
    assert finding["detail"]
    assert finding["coordinate"]["path"] == "templates/example.html"
    assert finding["observations"][0]["coordinate"]["facet"] == Facet.FILE
    project.inventory["file_only"] = [{"path": "templates/example.html", "reason": "Presentation template."}]
    accepted = project.publish([unit])
    project.accept(accepted)
    other = files.install("example.html.bak")
    extra = project.report()["comparison"]
    assert {(item["kind"], item["coordinate"]["facet"]) for item in extra["findings"]} == {
        (Finding.UNEXPECTED, Facet.FILE),
        (Finding.UNVERIFIED, Facet.DECLARATION),
    }
    assert {item["coordinate"]["path"] for item in extra["findings"]} == {"templates/example.html.bak"}
    other.unlink()
    template.unlink()
    missing = project.report()["comparison"]
    (absent,) = missing["findings"]
    assert absent["kind"] == Finding.MISSING
    assert absent["coordinate"]["path"] == "templates/example.html"
    assert missing["scope"]["inventory_counts"]["file_only_files"] == 0
    files.install()
    recovered = project.report()["comparison"]
    assert recovered["conclusion"] == Conclusion.CONFORMS
    assert recovered["scope"]["inventory"] == accepted["inventory"]
    assert recovered["scope"]["inventory_counts"]["file_only_files"] == 1
    assert recovered["inputs"]["filesystem_digest"] == unknown["inputs"]["filesystem_digest"]
    assert recovered["inputs"]["manifest_digest"] != unknown["inputs"]["manifest_digest"]


def test_file_only_asset_cannot_swallow_a_real_declaration(project: Project, factory: Factory) -> None:
    fixture = CoverageFixture(project, factory)
    path = fixture.extra("src/example/imported", variant=Source.MISSING_CLASS)
    project.inventory["coverage"] = "closed"
    project.inventory["file_only"] = [{"path": "src/example/imported/service.py", "reason": "Third party asset."}]
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 2
    assert comparison["unverified_count"] == 0
    assert {(item["coordinate"]["facet"], tuple(item["coordinate"]["owners"])) for item in comparison["findings"]} == {
        (Facet.FILE, ()),
        (Facet.DECLARATION, ("ExampleOther",)),
    }
    assert comparison["scope"]["inventory_counts"]["observed_declarations"] == 2
    path.unlink()
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


def test_excluded_directory_is_a_segment_and_never_a_filename(project: Project, factory: Factory) -> None:
    fixture = CoverageFixture(project, factory)
    fixture.extra("src/example/build")
    fixture.extra("src/example/nested/build")
    similar = fixture.extra("src/example/build-old")
    filename = fixture.extra("src/example/other").rename(project.root / "src/example/other/build")
    project.inventory["coverage"] = "closed"
    project.inventory["excluded_directories"] = [{"name": "build", "reason": "Compiler output."}]
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["scope"]["inventory_counts"]["excluded_files"] == 2
    assert comparison["scope"]["inventory_counts"]["observed_files"] == 3
    assert comparison["failed_count"] == 3
    assert comparison["unverified_count"] == 1
    assert {item["coordinate"]["path"] for item in comparison["findings"]} == {
        "src/example/build-old/service.py",
        "src/example/other/build",
    }
    similar.unlink()
    filename.unlink()
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


def test_cycle_prevents_closed_proof_without_invalidating_positive_bindings(project: Project) -> None:
    source = project.root / "src/example"
    project.inventory["coverage"] = "closed"
    project.inventory["file_scan_policy"]["follow_symlinks"] = True
    project.activate()
    report = project.report()
    pages = ArtifactPages(project, report["revision"])
    before = pages.read()
    loop = source / "cycle"
    loop.symlink_to(source, target_is_directory=True)
    try:
        pages.read(HTTPStatus.UNPROCESSABLE_ENTITY)
        comparison = project.report()["comparison"]
        assert comparison["conclusion"] == Conclusion.UNVERIFIED
        (finding,) = comparison["findings"]
        assert finding["reason"] == "incomplete_inventory"
        assert finding["assertion_reference"] == {"kind": "coverage", "unit_key": "package"}
        assert all(
            item["status"] == "verified"
            for item in comparison["receipts"]
            if item["assertion_reference"]["kind"] != "coverage"
        )
        assert comparison["inputs"]["captures"] == report["comparison"]["inputs"]["captures"]
        assert comparison["inputs"]["filesystem_digest"] != report["comparison"]["inputs"]["filesystem_digest"]
    finally:
        loop.unlink()
    assert pages.read() == before
    assert project.report() == report


def test_declared_mode_discloses_gaps_without_claiming_closed_proof(project: Project, factory: Factory) -> None:
    fixture = CoverageFixture(project, factory)
    fixture.extra("src/example/other")
    original = project.activate()
    report = project.report()
    declared = report["comparison"]
    assert declared["conclusion"] == Conclusion.CONFORMS
    assert declared["scope"]["inventory"]["coverage"] == "declared"
    assert not any(item["assertion_reference"]["kind"] == "coverage" for item in declared["receipts"])
    project.inventory["coverage"] = "closed"
    replacement = project.publish([project.unit])
    assert project.report() == report
    project.accept(replacement)
    pages = ArtifactPages(project, report["revision"])
    pages.read(HTTPStatus.UNPROCESSABLE_ENTITY)
    closed = project.report()["comparison"]
    assert closed["failed_count"] == 2
    assert declared["scope"]["inventory_counts"] == closed["scope"]["inventory_counts"]
    assert declared["inputs"]["filesystem_digest"] == closed["inputs"]["filesystem_digest"]
    assert declared["inputs"]["manifest_digest"] != closed["inputs"]["manifest_digest"]
    project.accept(original)
    assert project.report()["comparison"] == declared


def test_language_observation_survives_a_narrower_file_traversal(project: Project, factory: Factory) -> None:
    fixture = CoverageFixture(project, factory)
    external = fixture.extra("generated", variant=Source.MISSING_CLASS)
    link = project.root / "src/example/imported"
    link.symlink_to(external.parent, target_is_directory=True)
    project.inventory["coverage"] = "closed"
    scope = project.unit["correspondence"]["scopes"][0]
    scope["scan_policy"]["follow_symlinks"] = True
    project.unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    original = project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    (unexpected,) = [item for item in comparison["findings"] if item["kind"] == Finding.UNEXPECTED]
    assert unexpected["coordinate"]["owners"] == ["ExampleOther"]
    assert unexpected["coordinate"]["path"] == "src/example/imported/service.py"
    assert comparison["scope"]["inventory_counts"]["observed_declarations"] == 2
    assert comparison["scope"]["inventory_counts"]["observed_files"] == 1
    project.inventory["exclusions"] = [{"path": "src/example/imported", "reason": "Generated sources."}]
    project.activate()
    excluded = project.report()["comparison"]
    assert excluded["conclusion"] == Conclusion.CONFORMS
    assert excluded["scope"]["inventory_counts"]["observed_declarations"] == 1
    assert excluded["inputs"]["captures"] == comparison["inputs"]["captures"]
    project.inventory["exclusions"] = []
    scope["profile"] = factory.documents.retired_profile(Language.PYTHON)
    project.unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.activate()
    unknown = project.report()["comparison"]
    (incomplete,) = [
        item for item in unknown["findings"] if item["coordinate"]["path"] == "src/example/imported/service.py"
    ]
    assert incomplete["reason"] == "incomplete_inventory"
    assert all(obs["coordinate"]["facet"] != Facet.FILE for obs in incomplete["observations"])
    link.unlink()
    project.accept(original)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
