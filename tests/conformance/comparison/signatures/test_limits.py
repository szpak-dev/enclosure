from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "language,document,source",
    (
        (Language.PYTHON, Document.NESTED_CLASS, Source.NESTED),
        (Language.PYTHON, Document.SEQUENCE_CLASS, Source.SEQUENCE),
        (Language.TYPESCRIPT, Document.SEQUENCE_CLASS, Source.SEQUENCE),
        (Language.JAVA, Document.SEQUENCE_CLASS, Source.SEQUENCE),
    ),
)
def test_recursive_types(
    factory: Factory, tmp_path: Path, language: Language, document: Document, source: Source
) -> None:
    project = factory.project(tmp_path, language, document, source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison
    assert comparison["findings"] == []


@pytest.mark.parametrize(
    "project_language,source",
    (
        (Language.TYPESCRIPT, Source.UNION),
        (Language.TYPESCRIPT, Source.CALLABLE),
        (Language.TYPESCRIPT, Source.LITERAL),
        (Language.TYPESCRIPT, Source.ABSENT_ANNOTATION),
        (Language.PHP, Source.UNION),
    ),
    scope="module",
)
def test_language_specific_forms_are_not_silently_matched(
    project: Project, project_language: Language, source: Source
) -> None:
    project.source(source, project_language)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    assert comparison["findings"]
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


def test_contradiction_takes_precedence_over_unknown(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, source=Source.MIXED_OUTCOMES)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 1
    assert comparison["unverified_count"] == 2
    assert {item["coordinate"]["facet"]: item["kind"] for item in comparison["findings"]} == {
        Facet.PROPERTY_TYPE: Finding.MISMATCHED,
        Facet.RESULT: Finding.UNVERIFIED,
        Facet.RESULT_TYPE: Finding.UNVERIFIED,
    }
    assert len(comparison["receipts"]) == 9
    project.source(Source.BASELINE)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
