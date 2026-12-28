import pytest

from ...fixtures import Conclusion, Facet, Finding, Language, Project, Source

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.health,
]


@pytest.mark.parametrize(
    "source,facet",
    (
        (Source.RENAMED_CLASS, Facet.DECLARATION),
        (Source.RENAMED_METHOD, Facet.OPERATION),
        (Source.RENAMED_PARAMETER, Facet.PARAMETERS),
    ),
)
@pytest.mark.parametrize("project_language", tuple(Language), scope="module")
def test_known_structure_cannot_hide_behind_unknown_types(
    project: Project, project_language: Language, source: Source, facet: Facet
) -> None:
    project.activate()
    before = project.report()
    original = next(item for item in before["comparison"]["receipts"] if item["coordinate"]["facet"] == facet)
    assert original["status"] == "verified"
    project.source(source, project_language)
    comparison = project.report()["comparison"]
    incomplete = project_language == Language.RUBY and source == Source.RENAMED_METHOD
    assert comparison["conclusion"] == (Conclusion.UNVERIFIED if incomplete else Conclusion.DOES_NOT_CONFORM), (
        comparison
    )
    finding = next(item for item in comparison["findings"] if item["coordinate"]["facet"] == facet)
    expected_kind = (
        Finding.UNVERIFIED
        if incomplete
        else Finding.MISMATCHED
        if source == Source.RENAMED_PARAMETER
        else Finding.MISSING
    )
    assert finding["kind"] == expected_kind
    if incomplete:
        assert finding["reason"] == "type_not_observed", finding
        assert finding["detail"] == "No complete positive evidence establishes this asserted facet."
    receipt = next(item for item in comparison["receipts"] if item["coordinate"]["facet"] == facet)
    assert receipt["status"] == ("unverified" if incomplete else "mismatched")
    assert receipt["coordinate"] == original["coordinate"]
    project.source(Source.BASELINE, project_language)
    assert project.report() == before
