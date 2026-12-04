from pathlib import Path
from shutil import copyfile

import pytest

from ..fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "source,facet",
    (
        (Source.PROPERTY_INTEGER, Facet.PROPERTY_TYPE),
        (Source.PARAMETER_INTEGER, Facet.PARAMETER_TYPE),
        (Source.RESULT_INTEGER, Facet.RESULT_TYPE),
    ),
)
def test_type_drift_coordinates(project: Project, source: Source, facet: Facet) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 1
    finding = comparison["findings"][0]
    assert finding["kind"] == Finding.MISMATCHED
    assert finding["coordinate"]["facet"] == facet
    assert finding["coordinate"]["path"] == "src/example/service.py"
    assert finding["coordinate"]["owners"] == ["ExampleService"]


@pytest.mark.parametrize(
    "source,facet",
    (
        (Source.MISSING_CLASS, Facet.DECLARATION),
        (Source.MISSING_PROPERTY, Facet.PROPERTY),
        (Source.MISSING_METHOD, Facet.OPERATION),
    ),
)
def test_cross_file_decoy_cannot_match(project: Project, source: Source, facet: Facet) -> None:
    project.activate()
    copyfile(project.documents.source(Language.PYTHON, Source.BASELINE), project.root / "src/example/other.py")
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    missing = [item for item in comparison["findings"] if item["kind"] == Finding.MISSING]
    assert any(item["coordinate"]["facet"] == facet for item in missing)
    assert all(item["coordinate"]["path"] == "src/example/service.py" for item in missing)


@pytest.mark.parametrize("source", (Source.RENAMED_PARAMETER, Source.EXTRA_PARAMETER, Source.NO_PARAMETERS))
def test_parameter_names_and_count_are_obligations(project: Project, source: Source) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert any(
        item["kind"] == Finding.MISMATCHED and item["coordinate"]["facet"] == Facet.PARAMETERS
        for item in comparison["findings"]
    )


@pytest.mark.parametrize(
    "source,reason",
    (
        (Source.UNION, "unsupported_source_form"),
        (Source.CALLABLE, "unsupported_source_form"),
        (Source.LITERAL, "no_applicable_rule"),
        (Source.ABSENT_ANNOTATION, "type_not_observed"),
        (Source.AMBIGUOUS_CLASS, "ambiguous_declaration"),
        (Source.AMBIGUOUS_METHOD, "ambiguous_operation"),
    ),
)
def test_unverified_reasons(project: Project, source: Source, reason: str) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison
    assert comparison["failed_count"] == 0
    assert any(item["reason"] == reason for item in comparison["findings"]), comparison
    assert all(item["kind"] == Finding.UNVERIFIED and item["detail"] for item in comparison["findings"])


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


def test_scan_policy_prunes_malformed_dump_files(project: Project) -> None:
    project.activate()
    excluded = project.root / "src/example/.dev"
    excluded.mkdir()
    copyfile(project.documents.source(Language.PYTHON, Source.MALFORMED), excluded / "dump.py")
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.parametrize(
    "language,expected",
    (
        (Language.PYTHON, Conclusion.CONFORMS),
        (Language.TYPESCRIPT, Conclusion.CONFORMS),
        (Language.PHP, Conclusion.CONFORMS),
        (Language.JAVA, Conclusion.CONFORMS),
        (Language.RUBY, Conclusion.UNVERIFIED),
    ),
)
def test_language_capability_matrix(factory: Factory, tmp_path: Path, language: Language, expected: Conclusion) -> None:
    project = factory.project(tmp_path, language)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == expected, comparison
    assert len(comparison["receipts"]) == 9
    assert {item["coordinate"]["facet"] for item in comparison["receipts"]} == set(Facet)
    assert len(comparison["inputs"]["captures"]) == 1
    assert all(item["scope_key"] == language for item in comparison["inputs"]["captures"])
    assert all(
        item["kind"] == Finding.UNVERIFIED and item["reason"] and item["detail"] for item in comparison["findings"]
    )


@pytest.mark.parametrize(
    "language,document,source",
    (
        (Language.PYTHON, Document.NESTED_CLASS, Source.NESTED),
        (Language.PYTHON, Document.SEQUENCE_CLASS, Source.SEQUENCE),
        (Language.TYPESCRIPT, Document.SEQUENCE_CLASS, Source.SEQUENCE),
        (Language.JAVA, Document.SEQUENCE_CLASS, Source.SEQUENCE),
        (Language.PYTHON, Document.VOID_CLASS, Source.VOID),
        (Language.TYPESCRIPT, Document.VOID_CLASS, Source.VOID),
        (Language.PHP, Document.VOID_CLASS, Source.VOID),
        (Language.JAVA, Document.VOID_CLASS, Source.VOID),
    ),
)
def test_recursive_types_and_void(
    factory: Factory, tmp_path: Path, language: Language, document: Document, source: Source
) -> None:
    project = factory.project(tmp_path, language, document, source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison
    assert comparison["findings"] == []


@pytest.mark.parametrize(
    "language,source",
    (
        (Language.TYPESCRIPT, Source.UNION),
        (Language.TYPESCRIPT, Source.CALLABLE),
        (Language.TYPESCRIPT, Source.LITERAL),
        (Language.TYPESCRIPT, Source.ABSENT_ANNOTATION),
        (Language.PHP, Source.UNION),
    ),
)
def test_language_specific_forms_are_not_silently_matched(
    factory: Factory, tmp_path: Path, language: Language, source: Source
) -> None:
    project = factory.project(tmp_path, language, source=source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    assert comparison["findings"]
    assert all(
        item["kind"] == Finding.UNVERIFIED and item["reason"] and item["detail"] for item in comparison["findings"]
    )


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


def test_missing_result_annotation_is_not_positive_evidence_of_no_result(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.VOID_CLASS, source=Source.MISSING_RESULT_ANNOTATION)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison
    assert comparison["failed_count"] == 0
    assert any(
        item["coordinate"]["facet"] == Facet.RESULT and item["reason"] == "type_not_observed"
        for item in comparison["findings"]
    )


def test_contradiction_takes_precedence_over_unknown(project: Project) -> None:
    project.source(Source.MIXED_OUTCOMES)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 1
    assert comparison["unverified_count"] == 1
    assert {item["coordinate"]["facet"]: item["kind"] for item in comparison["findings"]} == {
        Facet.PROPERTY_TYPE: Finding.MISMATCHED,
        Facet.RESULT_TYPE: Finding.UNVERIFIED,
    }
    assert len(comparison["receipts"]) == 9
    project.source(Source.BASELINE)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
