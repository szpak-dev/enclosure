from copy import deepcopy
from http import HTTPStatus
from pathlib import Path

import pytest
from pydantic import JsonValue

from ...fixtures import Conclusion, Document, Facet, Factory, Project, Source

pytestmark = pytest.mark.django_db


@pytest.fixture
def omission(project: Project) -> dict[str, JsonValue]:
    return {
        "coordinate": {
            "diagram_id": project.classes["id"],
            "diagram_revision": project.classes["revision"],
            "class_element_id": "example-service",
            "member": {"kind": "property", "name": "value"},
            "facet": "type",
        },
        "reason": "Example intentionally unconstrained property type.",
    }


@pytest.mark.parametrize(
    "field,value",
    (
        ("diagram_id", "example-missing"),
        ("diagram_revision", 999),
        ("class_element_id", "example-missing"),
        ("member", {"kind": "property", "name": "absent"}),
        ("member", {"kind": "parameter", "operation_position": 0, "position": 1, "name": "request"}),
    ),
)
def test_omission_must_resolve_one_exact_revision_scoped_facet(
    project: Project, omission: dict[str, JsonValue], field: str, value: JsonValue
) -> None:
    omission["coordinate"][field] = value
    unit = {**project.unit, "omitted_facets": [omission]}
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_duplicate_omission_is_rejected(project: Project, omission: dict[str, JsonValue]) -> None:
    unit = {**project.unit, "omitted_facets": [omission, omission]}
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.health
def test_omission_removes_only_selected_type_and_does_not_claim_verification(
    project: Project, omission: dict[str, JsonValue]
) -> None:
    unit = deepcopy(project.unit)
    unit["omitted_facets"] = [omission]
    project.accept(project.publish([unit]))
    project.source(Source.PROPERTY_INTEGER)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS
    assert [item["coordinate"]["facet"] for item in comparison["scope"]["omitted_assertions"]] == [Facet.PROPERTY_TYPE]
    assert comparison["scope"]["omitted_assertions"][0]["omission"] == omission
    assert all(item["coordinate"]["facet"] != Facet.PROPERTY_TYPE for item in comparison["receipts"])
    project.source(Source.PARAMETER_INTEGER)
    assert project.report()["comparison"]["failed_count"] == 1
    project.source(Source.MISSING_PROPERTY)
    assert any(item["coordinate"]["facet"] == Facet.PROPERTY for item in project.report()["comparison"]["findings"])


@pytest.mark.parametrize(
    "member,facet",
    (
        ({"kind": "operation", "position": 1, "name": "execute"}, "result"),
        ({"kind": "operation", "position": 0, "name": "example_wrong"}, "result"),
        ({"kind": "operation", "position": 0, "name": "execute"}, "type"),
        ({"kind": "parameter", "operation_position": 1, "position": 0, "name": "request"}, "type"),
        ({"kind": "parameter", "operation_position": 0, "position": 0, "name": "example_wrong"}, "type"),
        ({"kind": "parameter", "operation_position": 0, "position": 0, "name": "request"}, "result"),
    ),
)
def test_invalid_member_omission_is_atomic(
    project: Project, omission: dict[str, JsonValue], member: dict[str, JsonValue], facet: str
) -> None:
    omission["coordinate"]["member"] = member
    omission["coordinate"]["facet"] = facet
    project.api.post(
        project.publications_url(),
        project.publication_body([{**project.unit, "omitted_facets": [omission]}]),
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    omission["coordinate"]["member"] = {"kind": "parameter", "operation_position": 0, "position": 0, "name": "request"}
    omission["coordinate"]["facet"] = "type"
    assert project.publish([{**project.unit, "omitted_facets": [omission]}])["version"] == 1


@pytest.mark.health
@pytest.mark.parametrize(
    "member,facet,source,omitted",
    (
        (
            {"kind": "parameter", "operation_position": 0, "position": 0, "name": "request"},
            "type",
            Source.PARAMETER_INTEGER,
            (Facet.PARAMETER_TYPE,),
        ),
        (
            {"kind": "operation", "position": 0, "name": "execute"},
            "result",
            Source.RESULT_INTEGER,
            (Facet.RESULT, Facet.RESULT_TYPE),
        ),
    ),
)
def test_member_omission_is_local_to_one_view(
    project: Project,
    omission: dict[str, JsonValue],
    member: dict[str, JsonValue],
    facet: str,
    source: Source,
    omitted: tuple[Facet, ...],
) -> None:
    second = project.authoring.classes()
    unit = deepcopy(project.unit)
    unit["diagrams"].append(
        {"diagram_id": second["id"], "expected_revision": second["revision"], "kind": "classDiagram"}
    )
    unit["placements"].append({**unit["placements"][0], "class_diagram_id": second["id"]})
    unit["authoring"] = project.authoring.context()
    omission["coordinate"]["member"] = member
    omission["coordinate"]["facet"] = facet
    unit["omitted_facets"] = [omission]
    project.accept(project.publish([unit]))
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 1
    assert comparison["findings"][0]["assertion_reference"]["owner"]["diagram_id"] == second["id"]
    assert {item["coordinate"]["facet"] for item in comparison["scope"]["omitted_assertions"]} == set(omitted)
    assert all(item["omission"] == omission for item in comparison["scope"]["omitted_assertions"])
    first_receipts = [
        item
        for item in comparison["receipts"]
        if item["coordinate"]["facet"] not in (Facet.FILE, Facet.DECLARATION)
        and item["assertion_reference"]["owner"]["diagram_id"] == project.classes["id"]
    ]
    assert len(first_receipts) == 7 - len(omitted)
    assert all(item["status"] == "verified" for item in first_receipts)
    assert all(item["coordinate"]["facet"] not in omitted for item in first_receipts)
    project.source(Source.RENAMED_PARAMETER)
    assert any(item["coordinate"]["facet"] == Facet.PARAMETERS for item in project.report()["comparison"]["findings"])
    project.source(Source.BASELINE)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.health
def test_parameter_omission_preserves_other_positions(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.POSITION_CLASS, source=Source.POSITION_MISMATCH)
    omission = {
        "coordinate": {
            "diagram_id": project.classes["id"],
            "diagram_revision": project.classes["revision"],
            "class_element_id": "example-service",
            "member": {"kind": "parameter", "operation_position": 0, "position": 1, "name": "count"},
            "facet": "type",
        },
        "reason": "Example unconstrained second parameter type.",
    }
    project.accept(project.publish([{**project.unit, "omitted_facets": [omission]}]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS
    parameters = [item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.PARAMETER_TYPE]
    assert len(parameters) == 1
    assert parameters[0]["coordinate"]["member"]["position"] == 0
    assert parameters[0]["status"] == "verified"
    project.source(Source.POSITION_FIRST_MISMATCH)
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 1
    assert comparison["findings"][0]["coordinate"]["member"]["position"] == 0
    project.source(Source.POSITION)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
