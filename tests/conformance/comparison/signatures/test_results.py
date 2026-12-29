from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT, Language.PHP, Language.JAVA))
def test_explicit_no_result_contradicts_a_required_value(factory: Factory, tmp_path: Path, language: Language) -> None:
    project = factory.project(tmp_path, language, Document.CLASS, Source.VOID)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    (result,) = [item for item in comparison["findings"] if item["coordinate"]["facet"] == Facet.RESULT]
    assert result["kind"] == Finding.MISMATCHED
    assert result["differences"][0]["expected"] == {"kind": "ResultFact", "has_value": True}
    assert result["differences"][0]["observed"] == {"kind": "ResultFact", "has_value": False}
    assert result["provenance"]["source_evidence"]
    project.source(Source.BASELINE, language)
    recovered = project.report()["comparison"]
    assert recovered["conclusion"] == Conclusion.CONFORMS
    assert len(recovered["receipts"]) == 9


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT, Language.PHP, Language.JAVA))
def test_no_result_requires_an_explicit_declaration(factory: Factory, tmp_path: Path, language: Language) -> None:
    project = factory.project(tmp_path, language, Document.VOID_CLASS, Source.BASELINE)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    (result,) = comparison["findings"]
    assert result["coordinate"]["facet"] == Facet.RESULT
    assert result["kind"] == Finding.MISMATCHED
    assert result["differences"][0]["expected"] == {"kind": "ResultFact", "has_value": False}
    assert result["differences"][0]["observed"] == {"kind": "ResultFact", "has_value": True}
    project.source(Source.VOID, language)
    recovered = project.report()["comparison"]
    assert recovered["conclusion"] == Conclusion.CONFORMS
    assert recovered["findings"] == []
    assert len(recovered["receipts"]) == 8
    assert {r["coordinate"]["facet"] for r in recovered["receipts"]} == set(Facet) - {Facet.RESULT_TYPE}
    (receipt,) = [r for r in recovered["receipts"] if r["coordinate"]["facet"] == Facet.RESULT]
    assert receipt["status"] == "verified" and receipt["provenance"]["source_evidence"]


def test_untyped_ruby_method_cannot_establish_no_result(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.RUBY, Document.VOID_CLASS, Source.BASELINE)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    (result,) = [item for item in comparison["findings"] if item["coordinate"]["facet"] == Facet.RESULT]
    assert result["kind"] == Finding.UNVERIFIED and result["provenance"]["source_evidence"]


def test_void_lookalike_with_arguments_is_unverified(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.VOID_CLASS, source=Source.VOID_ARGUMENTS)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    (finding,) = comparison["findings"]
    assert finding["coordinate"]["facet"] == Facet.RESULT
    assert finding["reason"] == "no_applicable_rule"
    assert finding["provenance"]["source_evidence"]
