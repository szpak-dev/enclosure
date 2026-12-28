from copy import deepcopy
from http import HTTPStatus
from pathlib import Path

import pytest

from ...coverage_fixture import CoverageFixture
from ...fixtures import Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", tuple(Language))
def test_filtered_language_cannot_claim_closed_coverage(factory: Factory, tmp_path: Path, language: Language) -> None:
    project = factory.project(tmp_path, language)
    unit = CoverageFixture(project, factory).closed()
    scope = unit["correspondence"]["scopes"][0]
    scope["scan_policy"]["excluded_patterns"] = [
        project.documents.source(language, Source.BASELINE).name.removesuffix(".fixture")
    ]
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert "unfiltered language scope" in error["detail"]
    assert project.activate()["version"] == 1
    comparison = project.report()["comparison"]
    coverage = [item for item in comparison["receipts"] if item["assertion_reference"]["kind"] == "coverage"]
    assert [item["status"] for item in coverage] == ["verified"]
    assert comparison["scope"]["inventory_counts"]["bound_declarations"] == 1


@pytest.mark.parametrize("root,reason", (("src/example", "competing scopes"), ("src", "exact inventory root")))
def test_overlapping_language_scopes_are_rejected(project: Project, factory: Factory, root: str, reason: str) -> None:
    unit = CoverageFixture(project, factory).overlapping(root)
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert reason in error["detail"]
    project.inventory["roots"][0]["scope_keys"].remove("example-overlap")
    assert project.activate()["version"] == 1
    assert project.report()["comparison"]["findings"] == []


def test_ambiguous_class_is_unverified_not_unexpected(project: Project, factory: Factory) -> None:
    project.source(Source.AMBIGUOUS_CLASS)
    project.accept(project.publish([CoverageFixture(project, factory).closed()]))
    comparison = project.report()["comparison"]
    assert not any(item["kind"] == Finding.UNEXPECTED for item in comparison["findings"]), comparison["findings"]
    (coverage,) = [item for item in comparison["receipts"] if item["assertion_reference"]["kind"] == "coverage"]
    assert coverage["status"] == "unverified"
    assert comparison["conclusion"] == "unverified"
    assert len(comparison["receipts"]) == 10
    assert any(item["assertion_reference"] == coverage["assertion_reference"] for item in comparison["findings"])
    project.source(Source.BASELINE)
    recovered = project.report()["comparison"]
    assert recovered["conclusion"] == "conforms"
    assert len(recovered["receipts"]) == 10
    assert all(item["status"] == "verified" for item in recovered["receipts"])


def test_repeated_views_share_coverage_but_keep_member_checks(project: Project, factory: Factory) -> None:
    second = project.authoring.classes()
    unit = CoverageFixture(project, factory).closed()
    unit["diagrams"].append(
        {"diagram_id": second["id"], "expected_revision": second["revision"], "kind": "classDiagram"}
    )
    unit["placements"].append({**deepcopy(unit["placements"][0]), "class_diagram_id": second["id"]})
    unit["authoring"] = project.authoring.context()
    project.accept(project.publish([unit]))
    project.source(Source.PROPERTY_INTEGER)
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 2
    assert {item["assertion_reference"]["owner"]["diagram_id"] for item in comparison["findings"]} == {
        project.classes["id"],
        second["id"],
    }
    assert (
        next(item for item in comparison["receipts"] if item["assertion_reference"]["kind"] == "coverage")["status"]
        == "verified"
    )
