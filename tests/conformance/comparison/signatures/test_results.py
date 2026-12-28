from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT, Language.PHP, Language.JAVA))
def test_no_result_spelling_cannot_prove_or_contradict_a_value(
    factory: Factory, tmp_path: Path, language: Language
) -> None:
    project = factory.project(tmp_path, language, Document.CLASS, Source.VOID)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    assert {item["coordinate"]["facet"] for item in comparison["findings"]} == {Facet.RESULT, Facet.RESULT_TYPE}
    assert all(
        item["kind"] == Finding.UNVERIFIED and item["provenance"]["source_evidence"] for item in comparison["findings"]
    )
    project.source(Source.BASELINE, language)
    recovered = project.report()["comparison"]
    assert recovered["conclusion"] == Conclusion.CONFORMS
    assert len(recovered["receipts"]) == 9


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT, Language.PHP, Language.JAVA))
def test_mapped_value_contradicts_void_but_a_name_alone_cannot_verify_it(
    factory: Factory, tmp_path: Path, language: Language
) -> None:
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
    unknown = project.report()["comparison"]
    assert unknown["conclusion"] == Conclusion.UNVERIFIED
    assert len(unknown["receipts"]) == 8
    assert {r["coordinate"]["facet"] for r in unknown["receipts"]} == set(Facet) - {Facet.RESULT_TYPE}
    (finding,) = unknown["findings"]
    assert finding["coordinate"]["facet"] == Facet.RESULT
    assert finding["kind"] == Finding.UNVERIFIED and finding["reason"] and finding["detail"]


def test_void_lookalike_with_arguments_is_unverified(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.VOID_CLASS, source=Source.VOID_ARGUMENTS)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    (finding,) = comparison["findings"]
    assert finding["coordinate"]["facet"] == Facet.RESULT
    assert finding["reason"] == "no_applicable_rule"
    assert finding["provenance"]["source_evidence"]
