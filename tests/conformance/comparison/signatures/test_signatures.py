from shutil import copyfile

import pytest

from ...fixtures import Conclusion, Facet, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "source,facet",
    (
        (Source.PROPERTY_INTEGER, Facet.PROPERTY_TYPE),
        (Source.PARAMETER_INTEGER, Facet.PARAMETER_TYPE),
        (Source.RESULT_INTEGER, Facet.RESULT_TYPE),
    ),
)
def test_type_drift_coordinates(project: Project, source: Source, facet: Facet) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert comparison["failed_count"] == 1
    finding = comparison["findings"][0]
    assert finding["kind"] == Finding.MISMATCHED
    assert finding["coordinate"]["facet"] == facet
    assert finding["coordinate"]["path"] == "src/example/service.py"
    assert finding["coordinate"]["owners"] == ["ExampleService"]


@pytest.mark.parametrize(
    "source,facet",
    (
        (Source.MISSING_CLASS, Facet.DECLARATION),
        (Source.MISSING_PROPERTY, Facet.PROPERTY),
        (Source.MISSING_METHOD, Facet.OPERATION),
    ),
)
def test_cross_file_decoy_cannot_match(project: Project, source: Source, facet: Facet) -> None:
    project.activate()
    copyfile(project.documents.source(Language.PYTHON, Source.BASELINE), project.root / "src/example/other.py")
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    missing = [item for item in comparison["findings"] if item["kind"] == Finding.MISSING]
    assert any(item["coordinate"]["facet"] == facet for item in missing)
    assert all(item["coordinate"]["path"] == "src/example/service.py" for item in missing)


@pytest.mark.parametrize("source", (Source.RENAMED_PARAMETER, Source.EXTRA_PARAMETER, Source.NO_PARAMETERS))
def test_parameter_names_and_count_are_obligations(project: Project, source: Source) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert any(
        item["kind"] == Finding.MISMATCHED and item["coordinate"]["facet"] == Facet.PARAMETERS
        for item in comparison["findings"]
    )


@pytest.mark.parametrize(
    "source,reason",
    (
        (Source.UNION, "unsupported_source_form"),
        (Source.CALLABLE, "unsupported_source_form"),
        (Source.LITERAL, "extraction_unsupported"),
        (Source.ABSENT_ANNOTATION, "type_not_observed"),
        (Source.AMBIGUOUS_CLASS, "ambiguous_declaration"),
        (Source.AMBIGUOUS_METHOD, "ambiguous_operation"),
    ),
)
def test_unverified_reasons(project: Project, source: Source, reason: str) -> None:
    project.activate()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison
    assert comparison["failed_count"] == 0
    assert any(item["reason"] == reason for item in comparison["findings"]), comparison
    assert all(item["kind"] == Finding.UNVERIFIED and item["detail"] for item in comparison["findings"])
