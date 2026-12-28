from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT))
def test_ordered_inputs_and_final_result_are_distinct_and_recoverable(
    callable_factory: Factory, tmp_path: Path, language: Language
) -> None:
    project = callable_factory.project(tmp_path, language, Document.CALLABLE_CLASS, Source.REVERSED_INPUTS)
    publication = project.activate()
    manifest = project.manifest(publication)
    (prop,) = [item for item in manifest["units"][0]["assertions"] if item["kind"] == "property"]
    expected = prop["type"]["reference"]
    assert expected["declaration"] == {"namespace": "uml.core", "key": "Callable"}
    assert [item["declaration"]["key"] for item in expected["arguments"]] == ["String", "Boolean", "String"]
    for source, keys in (
        (Source.REVERSED_INPUTS, ["Boolean", "String", "String"]),
        (Source.CHANGED_OUTPUT, ["String", "Boolean", "Boolean"]),
        (Source.ZERO_INPUTS, ["String"]),
    ):
        project.source(source, language)
        comparison = project.report()["comparison"]
        assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
        (finding,) = comparison["findings"]
        assert finding["kind"] == Finding.MISMATCHED
        assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
        (difference,) = finding["differences"]
        assert difference["expected"]["reference"] == expected
        observed = difference["observed"]["reference"]
        assert observed["declaration"] == expected["declaration"]
        assert [item["declaration"]["key"] for item in observed["arguments"]] == keys

    project.source(Source.ORDERED, language)
    restored = project.report()
    assert restored["comparison"]["conclusion"] == Conclusion.CONFORMS
    assert restored["comparison"]["findings"] == []
    assert project.report() == restored
    receipts = restored["comparison"]["receipts"]
    assert len(receipts) == 4
    assert all(r["status"] == "verified" and r["provenance"]["source_evidence"] for r in receipts)
    (typed,) = [r for r in receipts if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE]
    assert typed["provenance"]["profiles"] == [project.documents.profile(language)]
    assert {rule["reference"]["target"]["key"] for rule in typed["provenance"]["rules"]} == {"String", "Boolean"}


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT))
def test_zero_inputs_require_explicit_empty_parameter_list(
    callable_factory: Factory, tmp_path: Path, language: Language
) -> None:
    attack = Source.UNSPECIFIED if language == Language.PYTHON else Source.OPTIONAL_INPUT
    project = callable_factory.project(tmp_path, language, Document.ZERO_INPUT_CLASS, attack)
    project.activate()
    assert project.report()["comparison"]["conclusion"] == Conclusion.UNVERIFIED
    project.source(Source.ZERO_INPUTS, language)
    result = project.report()["comparison"]
    assert result["conclusion"] == Conclusion.CONFORMS
    assert result["findings"] == []
