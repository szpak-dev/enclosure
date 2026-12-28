from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "language,attack",
    (
        (Language.JAVA, Source.WILDCARD),
        (Language.TYPESCRIPT, Source.INTERSECTION),
        (Language.PHP, Source.NULLABLE),
    ),
)
def test_unsupported_structure_cannot_be_erased_to_its_scalar(
    factory: Factory, tmp_path: Path, language: Language, attack: Source
) -> None:
    project = factory.project(tmp_path, language, Document.PROPERTY_CLASS, attack)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    assert {item["coordinate"]["facet"] for item in comparison["findings"]} == {Facet.PROPERTY_TYPE}
    assert all(item["kind"] == Finding.UNVERIFIED and item["observations"] for item in comparison["findings"])
    project.source(Source.BASELINE, language)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


def test_java_list_requires_exact_name_and_one_argument(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.JAVA, Document.SEQUENCE_CLASS, Source.RAW_LIST)
    project.activate()
    raw = project.report()["comparison"]
    assert raw["conclusion"] == Conclusion.UNVERIFIED
    (missing,) = raw["findings"]
    assert missing["reason"] == "asserted_fact_loss"
    (rule,) = missing["provenance"]["rules"]
    assert rule["reference"]["target"] == {"namespace": "uml.core", "key": "Sequence"}
    assert rule["reference"]["selector"]["names"]["names"] == ["List"]
    project.source(Source.QUALIFIED_LIST, Language.JAVA)
    qualified = project.report()["comparison"]
    assert qualified["conclusion"] == Conclusion.UNVERIFIED
    (unknown,) = qualified["findings"]
    assert unknown["reason"] == "no_applicable_rule"
    assert rule not in unknown["provenance"]["rules"]
    project.source(Source.NAMED_LIST, Language.JAVA)
    accepted = project.report()["comparison"]
    assert accepted["conclusion"] == Conclusion.CONFORMS
    (receipt,) = [item for item in accepted["receipts"] if item["coordinate"]["facet"] == Facet.PROPERTY_TYPE]
    assert rule in receipt["provenance"]["rules"]


def test_php_string_contradicts_bytes(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.PHP, Document.BYTES_CLASS)
    project.activate()
    result = project.report()["comparison"]
    assert result["conclusion"] == Conclusion.DOES_NOT_CONFORM
    (finding,) = result["findings"]
    assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    (difference,) = finding["differences"]
    assert difference["expected"]["reference"]["declaration"]["key"] == "Bytes"
    assert difference["observed"]["reference"]["declaration"]["key"] == "String"


def test_untyped_ruby_block_cannot_prove_a_parameter_type(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.RUBY, Document.OPERATION_CLASS, Source.UNTYPED_BLOCK)
    project.activate()
    result = project.report()["comparison"]
    assert result["conclusion"] == Conclusion.UNVERIFIED
    (receipt,) = [item for item in result["receipts"] if item["coordinate"]["facet"] == Facet.PARAMETER_TYPE]
    assert receipt["status"] == "unverified"
    assert any(
        item["reason"] == "type_not_observed" and item["coordinate"] == receipt["coordinate"]
        for item in result["findings"]
    )
