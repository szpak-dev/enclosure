from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "source",
    (
        Source.ANNOTATED_INTEGER,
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
    (receipt,) = [item for item in comparison["receipts"] if item["status"] == "unverified"]
    assert receipt["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    for finding in comparison["findings"]:
        assert finding["coordinate"] == receipt["coordinate"]
        assert finding["detail"] and finding["observations"]
    reasons = {item["reason"] for item in comparison["findings"]}
    if source == Source.ENUM_RESTRICTION:
        assert reasons == {"unresolved_nominal_identity"}
    elif source == Source.ANNOTATED_MISSING_TYPE:
        assert reasons == {"no_applicable_rule"}
    else:
        expected = {"extraction_unsupported", "unsupported_source_form"}
        if source == Source.ANNOTATED_UNKNOWN:
            expected.add("no_applicable_rule")
        assert reasons == expected
    project.source(Source.BASELINE)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.parametrize("source", (Source.ANNOTATED, Source.ANNOTATED_QUALIFIED, Source.ANNOTATED_EXTENSIONS))
def test_metadata_wrappers_require_public_type_evidence(project: Project, source: Source) -> None:
    project.source(source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    assert len(comparison["receipts"]) == 9
    uncertain = {Facet.PROPERTY_TYPE, Facet.PARAMETER_TYPE, Facet.RESULT_TYPE, Facet.RESULT}
    assert {item["coordinate"]["facet"] for item in comparison["findings"]} == uncertain
    for receipt in comparison["receipts"]:
        if receipt["coordinate"]["facet"] in uncertain:
            assert receipt["status"] == "unverified"
            assert receipt["provenance"]["profiles"] == [project.documents.profile(Language.PYTHON)]
            assert receipt["provenance"]["source_evidence"]
        else:
            assert receipt["status"] == "verified"
    assert "permitted_values" in comparison["scope"]["excluded_characteristics"]
    assert "runtime_behavior" in comparison["scope"]["excluded_characteristics"]
    assert comparison["scope"]["omitted_assertions"] == []


@pytest.mark.parametrize("source", (Source.ANNOTATED_REPEATED, Source.ANNOTATED_NESTED))
def test_unresolved_metadata_inside_collection_blocks_verification(
    factory: Factory, tmp_path: Path, source: Source
) -> None:
    project = factory.project(tmp_path, document=Document.SEQUENCE_CLASS, source=source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert {item["reason"] for item in comparison["findings"]} == {"extraction_unsupported", "unsupported_source_form"}
    assert {item["coordinate"]["facet"] for item in comparison["findings"]} == {Facet.PROPERTY_TYPE}
    assert all(item["provenance"]["source_evidence"] for item in comparison["findings"])
    (receipt,) = [item for item in comparison["receipts"] if item["status"] == "unverified"]
    assert {rule["reference"]["target"]["key"] for rule in receipt["provenance"]["rules"]} == {"String"}
    project.source(Source.REPEATED_TUPLE)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


def test_metadata_change_refreshes_unverified_evidence(project: Project) -> None:
    project.source(Source.ANNOTATED)
    project.activate()
    before = project.report()
    project.source(Source.ANNOTATED_METADATA_CHANGE)
    after = project.report()
    assert before["comparison"]["conclusion"] == after["comparison"]["conclusion"] == Conclusion.UNVERIFIED
    assert before["revision"] != after["revision"]
    first = next(r for r in before["comparison"]["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE)
    second = next(r for r in after["comparison"]["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE)
    assert first["provenance"]["source_evidence"] != second["provenance"]["source_evidence"]
