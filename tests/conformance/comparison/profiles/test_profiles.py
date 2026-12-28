import pytest

from ...fixtures import Conclusion, Facet, Factory, Finding, Language, Project

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.health,
    pytest.mark.parametrize("project_language", tuple(Language), scope="module"),
]


def test_each_language_reports_its_own_pinned_evidence(
    factory: Factory, project: Project, project_language: Language
) -> None:
    project.activate()
    comparison = project.report()["comparison"]
    expected = Conclusion.UNVERIFIED if project_language == Language.RUBY else Conclusion.CONFORMS
    assert comparison["conclusion"] == expected, comparison["findings"]
    assert comparison["failed_count"] == 0
    assert len(comparison["receipts"]) == 9
    for receipt in comparison["receipts"]:
        if receipt["coordinate"]["facet"] == Facet.FILE:
            continue
        assert receipt["provenance"]["profiles"] == [factory.documents.profile(project_language)]
        assert receipt["provenance"]["source_evidence"]
        for rule in receipt["provenance"]["rules"]:
            assert rule["reference"]["language"] == project_language
    if project_language == Language.RUBY:
        assert comparison["findings"]
        assert all(finding["reason"] and finding["detail"] for finding in comparison["findings"])
        assert all(
            receipt["status"] == "unverified"
            for receipt in comparison["receipts"]
            if receipt["coordinate"]["facet"] in (Facet.PROPERTY_TYPE, Facet.PARAMETER_TYPE, Facet.RESULT_TYPE)
        )
    assert {item["coordinate"]["facet"] for item in comparison["receipts"]} == set(Facet)
    (capture,) = comparison["inputs"]["captures"]
    assert capture["scope_key"] == project_language
    assert capture["profile"] == factory.documents.profile(project_language)
    assert all(
        item["kind"] == Finding.UNVERIFIED and item["reason"] and item["detail"] for item in comparison["findings"]
    )
