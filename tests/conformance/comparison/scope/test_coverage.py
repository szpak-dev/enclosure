from copy import deepcopy
from http import HTTPStatus
from shutil import copyfile

import pytest

from ...fixtures import Conclusion, Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_closed_coverage_reports_extras_from_complete_inventory(project: Project) -> None:
    project.inventory["coverage"] = "closed"
    project.activate()
    project.source(Source.SAME_FILE)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert any(
        item["kind"] == Finding.UNEXPECTED and item["coordinate"]["owners"] == ["ExampleRecord"]
        for item in comparison["findings"]
    )
    assert comparison["unverified_count"] == 0


def test_coverage_exclusion_suppresses_extras_but_does_not_change_scan_capture(project: Project) -> None:
    generated = project.root / "src/example/generated"
    generated.mkdir()
    copyfile(project.documents.source(Language.PYTHON, Source.MISSING_CLASS), generated / "other.py")
    project.inventory["coverage"] = "closed"
    project.activate()
    before = project.report()["comparison"]
    assert any(
        item["kind"] == Finding.UNEXPECTED and item["coordinate"]["path"] == "src/example/generated/other.py"
        for item in before["findings"]
    )
    project.inventory["exclusions"] = [{"path": "src/example/generated", "reason": "Example generated source."}]
    project.activate()
    after = project.report()["comparison"]
    assert after["conclusion"] == Conclusion.CONFORMS
    assert not any(item["kind"] == Finding.UNEXPECTED for item in after["findings"])
    assert after["inputs"]["captures"] == before["inputs"]["captures"]
    assert after["inputs"]["manifest_digest"] != before["inputs"]["manifest_digest"]


def test_report_exclusions_do_not_exclude_a_published_scope(project: Project, factory: Factory) -> None:
    project.activate()
    before = project.report()["comparison"]
    resolution = project.resolution
    current = project.api.get(f"/api/projects/{resolution['project']['id']}")
    project.api.put(
        f"/api/projects/{resolution['project']['id']}",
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
    project.source(Source.PROPERTY_INTEGER)
    after = project.report()["comparison"]
    assert after["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert after["inputs"]["configuration_digest"] == before["inputs"]["configuration_digest"]


def test_scope_scan_policy_changes_capture_and_unavailability_is_explicit(project: Project, factory: Factory) -> None:
    project.activate()
    before = project.report()["comparison"]
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    scope["scan_policy"]["excluded_patterns"] = ["service.py"]
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.accept(project.publish([unit]))
    after = project.report()["comparison"]
    assert after["inputs"]["captures"] != before["inputs"]["captures"]
    assert after["conclusion"] == Conclusion.UNVERIFIED
    assert after["failed_count"] == 0
    assert len(after["receipts"]) == 9
    assert all(
        item["status"] == ("verified" if item["coordinate"]["facet"] == Facet.FILE else "unverified")
        for item in after["receipts"]
    )
    assert all(item["kind"] == Finding.UNVERIFIED and item["reason"] and item["detail"] for item in after["findings"])
    facets = {item["coordinate"]["facet"] for item in after["findings"]}
    assert Facet.DECLARATION in facets
    assert Facet.FILE not in facets


def test_scope_symlink_policy_does_not_follow_unaccepted_external_source(project: Project, factory: Factory) -> None:
    external = project.root / "example-external"
    external.mkdir()
    copyfile(project.documents.source(Language.PYTHON, Source.MISSING_CLASS), external / "other.py")
    link = project.root / "src/example/linked"
    link.symlink_to(external, target_is_directory=True)
    project.inventory["coverage"] = "closed"
    project.activate()
    comparison = project.report()["comparison"]
    assert not any(
        item["kind"] == Finding.UNEXPECTED and item["coordinate"]["path"] == "src/example/linked/other.py"
        for item in comparison["findings"]
    )
    followed = deepcopy(project.unit)
    project.inventory["file_scan_policy"]["follow_symlinks"] = True
    scope = followed["correspondence"]["scopes"][0]
    scope["scan_policy"]["follow_symlinks"] = True
    followed["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.accept(project.publish([followed]))
    changed = project.report()["comparison"]
    assert changed["inputs"]["captures"] != comparison["inputs"]["captures"]
    assert any(
        item["kind"] == Finding.UNEXPECTED and item["coordinate"]["path"] == "src/example/linked/other.py"
        for item in changed["findings"]
    )


def test_coverage_exclusion_respects_path_segments(project: Project) -> None:
    for directory in ("generated", "generated-old"):
        target = project.root / "src/example" / directory
        target.mkdir()
        copyfile(project.documents.source(Language.PYTHON, Source.MISSING_CLASS), target / "other.py")
    project.inventory["coverage"] = "closed"
    project.inventory["exclusions"] = [{"path": "src/example/generated", "reason": "Example generated source."}]
    project.activate()
    excluded = project.report()["comparison"]
    unexpected = [item for item in excluded["findings"] if item["kind"] == Finding.UNEXPECTED]
    assert unexpected
    assert {item["coordinate"]["path"] for item in unexpected} == {"src/example/generated-old/other.py"}
    project.inventory["exclusions"] = []
    project.activate()
    restored = project.report()["comparison"]
    assert {item["coordinate"]["path"] for item in restored["findings"] if item["kind"] == Finding.UNEXPECTED} == {
        "src/example/generated/other.py",
        "src/example/generated-old/other.py",
    }
    assert restored["inputs"]["captures"] == excluded["inputs"]["captures"]


def test_declared_file_cannot_be_excluded(project: Project) -> None:
    accepted = project.activate()
    before = project.report()
    project.inventory["coverage"] = "closed"
    project.inventory["exclusions"] = [{"path": "src/example/service.py", "reason": "Example coverage exclusion."}]
    project.api.post(
        project.publications_url(), project.publication_body([project.unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert project.report() == before
    project.source(Source.PROPERTY_INTEGER)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 1
    assert len(comparison["receipts"]) == 9
    assert comparison["findings"][0]["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    project.inventory["exclusions"] = []
    recovered = project.publish([project.unit])
    assert recovered["version"] == accepted["version"] + 1
    project.accept(recovered)
    assert project.report()["comparison"]["failed_count"] == 1
