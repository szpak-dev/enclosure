from shutil import copyfile

import pytest

from ...fixtures import Conclusion, Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_source_drift_and_recovery(project: Project) -> None:
    project.activate()
    before = project.report()
    project.source(Source.PROPERTY_INTEGER)
    changed = project.report()
    project.source(Source.BASELINE)
    restored = project.report()
    assert changed["comparison"]["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert changed["comparison"]["inputs"]["manifest_digest"] == before["comparison"]["inputs"]["manifest_digest"]
    assert changed["comparison"]["inputs"]["captures"] != before["comparison"]["inputs"]["captures"]
    assert changed["revision"] != before["revision"]
    assert restored == before


@pytest.mark.parametrize("source", (Source.BASELINE, Source.SAME_FILE, Source.SEMANTICS))
def test_unasserted_content_is_ignored(project: Project, source: Source) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison
    assert comparison["findings"] == []
    assert len(comparison["receipts"]) == 9
    assert {item["coordinate"]["facet"] for item in comparison["receipts"]} == set(Facet)
    assert all(item["status"] == "verified" for item in comparison["receipts"])


def test_empty_file_proves_missing_class_instead_of_inventing_a_match(project: Project) -> None:
    project.activate()
    project.source(Source.EMPTY)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert any(
        item["kind"] == Finding.MISSING and item["coordinate"]["facet"] == Facet.DECLARATION
        for item in comparison["findings"]
    )


def test_scan_policy_prunes_malformed_dump_files(project: Project, factory: Factory) -> None:
    scope = project.unit["correspondence"]["scopes"][0]
    scope["scan_policy"]["excluded_patterns"] = [".dev"]
    project.unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.activate()
    excluded = project.root / "src/example/.dev"
    excluded.mkdir()
    copyfile(project.documents.source(Language.PYTHON, Source.MALFORMED), excluded / "dump.py")
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.parametrize(
    "source,expected",
    (
        (Source.PARTIAL_PROPERTIES, Conclusion.UNVERIFIED),
        (Source.PARTIAL_PROPERTIES_KNOWN, Conclusion.CONFORMS),
    ),
)
def test_partial_inventory_can_prove_present_facts_but_cannot_prove_absence(
    project: Project, source: Source, expected: Conclusion
) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == expected, comparison
    assert comparison["failed_count"] == 0
    assert all(
        item["kind"] == Finding.UNVERIFIED and item["reason"] and item["detail"] for item in comparison["findings"]
    )
