from copy import deepcopy
from shutil import copyfile

import pytest

from .fixtures import Conclusion, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_closed_coverage_reports_extra_classes_and_incomplete_filesystem_inventory(project: Project) -> None:
    unit = {**project.unit, "coverage": "closed"}
    project.accept(project.publish([unit]))
    project.source(Source.SAME_FILE)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert any(
        item["kind"] == Finding.UNEXPECTED and item["coordinate"]["owners"] == ["ExampleRecord"]
        for item in comparison["findings"]
    )
    assert any(
        item["kind"] == Finding.UNVERIFIED and item["reason"] == "incomplete_inventory"
        for item in comparison["findings"]
    )


def test_coverage_exclusion_suppresses_extras_but_does_not_change_scan_capture(project: Project) -> None:
    generated = project.root / "src/example/generated"
    generated.mkdir()
    copyfile(project.documents.source(Language.PYTHON, Source.MISSING_CLASS), generated / "other.py")
    closed = {**project.unit, "coverage": "closed"}
    project.accept(project.publish([closed]))
    before = project.report()["comparison"]
    assert any(
        item["kind"] == Finding.UNEXPECTED and item["coordinate"]["path"] == "src/example/generated/other.py"
        for item in before["findings"]
    )
    excluded = {**closed, "exclusions": [{"path": "generated", "reason": "Example generated source."}]}
    project.accept(project.publish([excluded]))
    after = project.report()["comparison"]
    assert after["conclusion"] == Conclusion.UNVERIFIED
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
    assert after["conclusion"] != Conclusion.CONFORMS
    assert after["findings"]


def test_scope_symlink_policy_does_not_follow_unaccepted_external_source(project: Project, factory: Factory) -> None:
    external = project.root / "example-external"
    external.mkdir()
    copyfile(project.documents.source(Language.PYTHON, Source.MISSING_CLASS), external / "other.py")
    link = project.root / "src/example/linked"
    link.symlink_to(external, target_is_directory=True)
    unit = {**project.unit, "coverage": "closed"}
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert not any(
        item["kind"] == Finding.UNEXPECTED and item["coordinate"]["path"] == "src/example/linked/other.py"
        for item in comparison["findings"]
    )
    followed = deepcopy(unit)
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
