from copy import deepcopy

import pytest

from ..fixtures import Conclusion, Facet, Factory, Finding, Language, Project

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


def test_retired_profile_never_falls_forward(factory: Factory, project: Project, project_language: Language) -> None:
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    scope["profile"] = factory.documents.retired_profile(project_language)
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
    assert comparison["failed_count"] == 0
    assert any(finding["reason"] == "unsupported_profile" for finding in comparison["findings"])
    assert all(
        receipt["status"] == "unverified"
        for receipt in comparison["receipts"]
        if receipt["coordinate"]["facet"] != Facet.FILE
    )


def test_other_language_profile_cannot_establish_facts(
    factory: Factory, project: Project, project_language: Language
) -> None:
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    foreign = Language.JAVA if project_language == Language.TYPESCRIPT else Language.TYPESCRIPT
    scope["profile"] = factory.documents.profile(foreign)
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
    assert comparison["failed_count"] == 0
    assert all(
        receipt["status"] == "unverified"
        for receipt in comparison["receipts"]
        if receipt["coordinate"]["facet"] != Facet.FILE
    )
    assert all(finding["reason"] and finding["detail"] for finding in comparison["findings"])


def test_language_capability_matrix(project: Project, project_language: Language) -> None:
    expected = Conclusion.UNVERIFIED if project_language == Language.RUBY else Conclusion.CONFORMS
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == expected, comparison
    assert len(comparison["receipts"]) == 9
    assert {item["coordinate"]["facet"] for item in comparison["receipts"]} == set(Facet)
    assert len(comparison["inputs"]["captures"]) == 1
    assert all(item["scope_key"] == project_language for item in comparison["inputs"]["captures"])
    assert all(
        item["kind"] == Finding.UNVERIFIED and item["reason"] and item["detail"] for item in comparison["findings"]
    )
