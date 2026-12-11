from pathlib import Path

import pytest

from ..fixtures import Conclusion, Document, Facet, Factory, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "source",
    (
        Source.ANNOTATED_UNKNOWN,
        Source.ANNOTATED_UNION,
        Source.ANNOTATED_LITERAL,
        Source.ANNOTATED_MISSING_METADATA,
        Source.ANNOTATED_MISSING_TYPE,
        Source.ENUM_RESTRICTION,
    ),
)
def test_annotation_cannot_hide_unproven_type(project: Project, source: Source) -> None:
    project.source(source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
    assert comparison["failed_count"] == 0
    assert len(comparison["findings"]) == 1
    finding = comparison["findings"][0]
    assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    assert finding["reason"] and finding["detail"]
    assert finding["observations"]
    project.source(Source.ANNOTATED)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


def test_annotation_preserves_underlying_type_mismatch(project: Project) -> None:
    project.source(Source.ANNOTATED_INTEGER)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 1
    difference = comparison["findings"][0]["differences"][0]
    assert difference["expected"]["reference"]["declaration"] == {"namespace": "uml.core", "key": "String"}
    assert difference["observed"]["reference"]["declaration"] == {"namespace": "uml.core", "key": "Integer"}


@pytest.mark.parametrize("source", (Source.ANNOTATED, Source.ANNOTATED_QUALIFIED, Source.ANNOTATED_EXTENSIONS))
def test_annotated_property_parameter_and_result_keep_structural_types(project: Project, source: Source) -> None:
    project.source(source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
    assert len(comparison["receipts"]) == 9
    typed = [
        receipt
        for receipt in comparison["receipts"]
        if receipt["coordinate"]["facet"] in (Facet.PROPERTY_TYPE, Facet.PARAMETER_TYPE, Facet.RESULT_TYPE)
    ]
    assert len(typed) == 3
    for receipt in typed:
        assert receipt["status"] == "verified"
        provenance = receipt["provenance"]
        assert len(provenance["profiles"]) == 1
        assert provenance["profiles"][0]["version"] == "4"
        assert any(
            rule["reference"] == {"family": "language", "language": "python", "key": "annotated"}
            for rule in provenance["rules"]
        )
        assert provenance["source_evidence"]
    assert "permitted_values" in comparison["scope"]["excluded_characteristics"]
    assert "runtime_behavior" in comparison["scope"]["excluded_characteristics"]
    assert comparison["scope"]["omitted_assertions"] == []


@pytest.mark.parametrize("source", (Source.ANNOTATED_REPEATED, Source.ANNOTATED_NESTED))
def test_annotated_collection_retains_its_element_type(factory: Factory, tmp_path: Path, source: Source) -> None:
    project = factory.project(tmp_path, document=Document.SEQUENCE_CLASS, source=source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
    typed = next(r for r in comparison["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE)
    assert len(typed["provenance"]["profiles"]) == 1
    assert len(typed["provenance"]["rules"]) >= 3


def test_metadata_change_retains_type_and_refreshes_evidence(project: Project) -> None:
    project.source(Source.ANNOTATED)
    project.activate()
    before = project.report()
    project.source(Source.ANNOTATED_METADATA_CHANGE)
    after = project.report()
    assert before["comparison"]["conclusion"] == after["comparison"]["conclusion"] == Conclusion.CONFORMS
    assert before["revision"] != after["revision"]
    first = next(r for r in before["comparison"]["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE)
    second = next(r for r in after["comparison"]["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE)
    assert first["provenance"]["source_evidence"] != second["provenance"]["source_evidence"]
