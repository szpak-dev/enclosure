from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "language,document,source",
    (
        (Language.PYTHON, Document.NESTED_CLASS, Source.NESTED_UNKNOWN),
        (Language.PYTHON, Document.MAP_CLASS, Source.WRONG_ARITY),
        (Language.PYTHON, Document.MAP_CLASS, Source.MAPPING_UNKNOWN),
        (Language.PYTHON, Document.SET_CLASS, Source.FROZENSET_UNKNOWN),
        (Language.TYPESCRIPT, Document.SEQUENCE_CLASS, Source.NESTED_UNION),
    ),
)
def test_unresolved_child_never_verifies_parent(
    factory: Factory, tmp_path: Path, language: Language, document: Document, source: Source
) -> None:
    project = factory.project(tmp_path, language, document, source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison
    assert comparison["failed_count"] == 0
    types = [item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.PROPERTY_TYPE]
    assert len(types) == 1
    assert types[0]["status"] == "unverified"
    assert all(item["reason"] and item["detail"] for item in comparison["findings"])
    restored = {
        Document.NESTED_CLASS: Source.NESTED,
        Document.MAP_CLASS: Source.MAP,
        Document.SET_CLASS: Source.FROZENSET,
        Document.SEQUENCE_CLASS: Source.SEQUENCE,
    }
    project.source(restored[document], language)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.parametrize(
    "language,document,source",
    (
        (Language.PYTHON, Document.SET_CLASS, Source.SET),
        (Language.PYTHON, Document.SET_CLASS, Source.FROZENSET),
        (Language.PYTHON, Document.MAP_CLASS, Source.MAP),
        (Language.PYTHON, Document.MAP_CLASS, Source.MAPPING),
        (Language.PYTHON, Document.BYTES_CLASS, Source.BYTES),
        (Language.TYPESCRIPT, Document.SET_CLASS, Source.SET),
        (Language.TYPESCRIPT, Document.MAP_REAL_CLASS, Source.MAP),
        (Language.PYTHON, Document.PRODUCT_CLASS, Source.PRODUCT),
        (Language.TYPESCRIPT, Document.PRODUCT_CLASS, Source.PRODUCT),
        (Language.TYPESCRIPT, Document.REAL_CLASS, Source.REAL),
        (Language.TYPESCRIPT, Document.BOOLEAN_CLASS, Source.BOOLEAN),
        (Language.JAVA, Document.SET_CLASS, Source.SET),
        (Language.JAVA, Document.MAP_CLASS, Source.MAP),
        (Language.JAVA, Document.INTEGER_CLASS, Source.BOXED),
        (Language.JAVA, Document.BOOLEAN_CLASS, Source.BOOLEAN),
    ),
)
def test_scalar_and_constructor_mapping(
    factory: Factory, tmp_path: Path, language: Language, document: Document, source: Source
) -> None:
    project = factory.project(tmp_path, language, document, source)
    publication = project.activate()
    manifest = project.manifest(publication)
    prop = next(item for item in manifest["units"][0]["assertions"] if item["kind"] == "property")
    expected = project.documents.read(Document.TYPE_EXPECTATIONS)[document]["expected"]
    assert prop["type"] == {"kind": "asserted", "reference": expected}
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison
    assert len(comparison["receipts"]) == 9
    assert all(item["status"] == "verified" for item in comparison["receipts"])
    assert {item["coordinate"]["facet"] for item in comparison["receipts"]} == set(Facet)
    assert comparison["findings"] == []


@pytest.mark.parametrize(
    "language,document,baseline,attack",
    (
        (Language.PYTHON, Document.NESTED_CLASS, Source.NESTED, Source.NESTED_MISMATCH),
        (Language.PYTHON, Document.MAP_CLASS, Source.MAP, Source.MAP_REVERSED),
        (Language.PYTHON, Document.MAP_CLASS, Source.MAPPING, Source.MAPPING_REVERSED),
        (Language.PYTHON, Document.SET_CLASS, Source.SET, Source.SEQUENCE_SET),
        (Language.PYTHON, Document.SET_CLASS, Source.FROZENSET, Source.SEQUENCE_SET),
        (Language.PYTHON, Document.PRODUCT_CLASS, Source.PRODUCT, Source.PRODUCT_REVERSED),
        (Language.TYPESCRIPT, Document.PRODUCT_CLASS, Source.PRODUCT, Source.PRODUCT_REVERSED),
    ),
)
def test_type_structure_is_ordered(
    factory: Factory, tmp_path: Path, language: Language, document: Document, baseline: Source, attack: Source
) -> None:
    project = factory.project(tmp_path, language, document, baseline)
    project.activate()
    before = project.report()
    project.source(attack, language)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 1
    finding = comparison["findings"][0]
    assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    difference = finding["differences"][0]
    expected = project.documents.read(Document.TYPE_EXPECTATIONS)[document]
    assert difference["expected"] == {"kind": "TypeFact", "reference": expected["expected"]}
    assert difference["observed"] == {"kind": "TypeFact", "reference": expected["observed"]}
    project.source(baseline, language)
    assert project.report() == before
