from copy import deepcopy
from pathlib import Path

import pytest

from ..fixtures import Conclusion, Facet, Factory, Language

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", tuple(Language))
def test_each_language_reports_its_own_pinned_evidence(factory: Factory, tmp_path: Path, language: Language) -> None:
    project = factory.project(tmp_path, language)
    project.activate()
    comparison = project.report()["comparison"]
    expected = Conclusion.UNVERIFIED if language == Language.RUBY else Conclusion.CONFORMS
    assert comparison["conclusion"] == expected, comparison["findings"]
    assert comparison["failed_count"] == 0
    assert len(comparison["receipts"]) == 9
    for receipt in comparison["receipts"]:
        if receipt["coordinate"]["facet"] == Facet.FILE:
            continue
        assert receipt["provenance"]["profiles"] == [factory.documents.profile(language)]
        assert receipt["provenance"]["source_evidence"]
        for rule in receipt["provenance"]["rules"]:
            assert rule["reference"]["language"] == language
    if language == Language.RUBY:
        assert comparison["findings"]
        assert all(finding["reason"] and finding["detail"] for finding in comparison["findings"])
        assert all(
            receipt["status"] == "unverified"
            for receipt in comparison["receipts"]
            if receipt["coordinate"]["facet"] in (Facet.PROPERTY_TYPE, Facet.PARAMETER_TYPE, Facet.RESULT_TYPE)
        )


@pytest.mark.parametrize("language", tuple(Language))
def test_retired_profile_never_falls_forward(factory: Factory, tmp_path: Path, language: Language) -> None:
    project = factory.project(tmp_path, language)
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    scope["profile"] = factory.documents.retired_profile(language)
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


@pytest.mark.parametrize("language", tuple(Language))
def test_other_language_profile_cannot_establish_facts(factory: Factory, tmp_path: Path, language: Language) -> None:
    project = factory.project(tmp_path, language)
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    foreign = Language.JAVA if language == Language.TYPESCRIPT else Language.TYPESCRIPT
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
