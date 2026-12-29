from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "language,attack",
    (
        (Language.PYTHON, Source.UNSPECIFIED),
        (Language.TYPESCRIPT, Source.OPTIONAL_INPUT),
        (Language.TYPESCRIPT, Source.REST_INPUT),
        (Language.PHP, Source.BARE_CALLABLE),
    ),
)
def test_incomplete_or_variable_inputs_cannot_prove_a_fixed_signature(
    callable_factory: Factory, tmp_path: Path, language: Language, attack: Source
) -> None:
    project = callable_factory.project(tmp_path, language, Document.CALLABLE_CLASS, attack)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    (finding,) = comparison["findings"]
    assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    assert finding["kind"] == Finding.UNVERIFIED and finding["observations"]
    assert (
        finding["reason"]
        == {
            Source.UNSPECIFIED: "rule_precondition_unproven",
            Source.OPTIONAL_INPUT: "unsupported_source_form",
            Source.REST_INPUT: "unsupported_source_form",
            Source.BARE_CALLABLE: "extraction_unsupported",
        }[attack]
    )


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT))
@pytest.mark.parametrize("attack", (Source.UNKNOWN_INPUTS, Source.UNKNOWN_RESULT, Source.NESTED_CHOICE))
def test_unresolved_children_produce_one_receipt_for_the_asserted_type(
    callable_factory: Factory, tmp_path: Path, language: Language, attack: Source
) -> None:
    project = callable_factory.project(tmp_path, language, Document.CALLABLE_CLASS, attack)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert len(comparison["receipts"]) == 4
    (receipt,) = [item for item in comparison["receipts"] if item["status"] == "unverified"]
    assert receipt["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    assert comparison["unverified_count"] == (2 if attack == Source.UNKNOWN_INPUTS else 1)
    for finding in comparison["findings"]:
        assert finding["coordinate"] == receipt["coordinate"]
        assert finding["reason"] == "no_applicable_rule"
        assert finding["provenance"]["source_evidence"] == receipt["provenance"]["source_evidence"]
    assert "String" in {rule["reference"]["target"]["key"] for rule in receipt["provenance"]["rules"]}
    project.source(Source.ORDERED, language)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
