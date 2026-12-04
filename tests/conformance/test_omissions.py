from copy import deepcopy
from http import HTTPStatus

import pytest
from pydantic import JsonValue

from .fixtures import Conclusion, Facet, Project, Source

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
    project.api.post(project.publications_url(), {"units": [unit]}, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_duplicate_omission_is_rejected(project: Project, omission: dict[str, JsonValue]) -> None:
    unit = {**project.unit, "omitted_facets": [omission, omission]}
    project.api.post(project.publications_url(), {"units": [unit]}, HTTPStatus.UNPROCESSABLE_ENTITY)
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
    assert [item["facet"] for item in comparison["scope"]["omitted_assertions"]] == [Facet.PROPERTY_TYPE]
    assert all(item["coordinate"]["facet"] != Facet.PROPERTY_TYPE for item in comparison["receipts"])
    project.source(Source.PARAMETER_INTEGER)
    assert project.report()["comparison"]["failed_count"] == 1
    project.source(Source.MISSING_PROPERTY)
    assert any(item["coordinate"]["facet"] == Facet.PROPERTY for item in project.report()["comparison"]["findings"])
