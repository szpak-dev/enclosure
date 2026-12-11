from pathlib import Path

import pytest

from ..fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_no_result_arguments_cannot_be_discarded(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.PYTHON, Document.VOID_CLASS, Source.VOID_ARGUMENTS)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
    assert comparison["failed_count"] == 0
    result = next(item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.RESULT)
    assert result["status"] == "unverified"
    finding = next(item for item in comparison["findings"] if item["coordinate"]["facet"] == Facet.RESULT)
    assert finding["reason"] == "rule_precondition_unproven"
    assert finding["detail"]
    assert finding["provenance"]["source_evidence"]
    project.source(Source.VOID)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT, Language.PHP, Language.JAVA))
@pytest.mark.parametrize(
    "document,source,declared_value",
    (
        (Document.CLASS, Source.VOID, True),
        (Document.VOID_CLASS, Source.BASELINE, False),
    ),
)
def test_value_and_void_are_contradictory(
    factory: Factory, tmp_path: Path, language: Language, document: Document, source: Source, declared_value: bool
) -> None:
    project = factory.project(tmp_path, language, document, source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    result = next(item for item in comparison["findings"] if item["coordinate"]["facet"] == Facet.RESULT)
    assert result["kind"] == Finding.MISMATCHED
    assert result["differences"][0]["expected"] == {"kind": "ResultFact", "has_value": declared_value}
    assert result["differences"][0]["observed"] == {"kind": "ResultFact", "has_value": not declared_value}
    types = [item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.RESULT_TYPE]
    assert len(types) == int(declared_value)
    assert all(item["status"] != "verified" for item in types)
    project.source(Source.BASELINE if declared_value else Source.VOID, language)
    restored = project.report()["comparison"]
    assert restored["conclusion"] == Conclusion.CONFORMS
    assert len(restored["receipts"]) == (9 if declared_value else 8)
    assert all(item["status"] == "verified" for item in restored["receipts"])
    assert sum(item["coordinate"]["facet"] == Facet.RESULT for item in restored["receipts"]) == 1
    assert sum(item["coordinate"]["facet"] == Facet.RESULT_TYPE for item in restored["receipts"]) == int(declared_value)
