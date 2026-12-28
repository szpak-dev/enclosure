from pathlib import Path

import pytest
from pydantic import JsonValue

from ...fixtures import Conclusion, Document, Facet, Factory, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "source,facet", ((Source.METHOD_PARAMETER, Facet.PARAMETER_TYPE), (Source.METHOD_RESULT, Facet.RESULT_TYPE))
)
def test_second_method_has_independent_coordinates(
    factory: Factory, tmp_path: Path, source: Source, facet: Facet
) -> None:
    project = factory.project(tmp_path, document=Document.METHODS_CLASS, source=Source.METHODS)
    project.activate()
    before = project.report()
    project.source(source)
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 1
    finding = comparison["findings"][0]
    assert finding["coordinate"]["facet"] == facet
    assert finding["assertion_reference"]["position"] == 1
    expected_member = (
        {"kind": "ParameterCoordinate", "operation": "inspect", "position": 0}
        if facet == Facet.PARAMETER_TYPE
        else {"kind": "NamedMemberCoordinate", "name": "inspect"}
    )
    assert finding["coordinate"]["member"] == expected_member
    first = [
        item
        for item in comparison["receipts"]
        if item["assertion_reference"]["kind"] == "method" and item["assertion_reference"]["position"] == 0
    ]
    assert len(first) == 5
    assert all(item["status"] == "verified" for item in first)
    project.source(Source.METHODS)
    assert project.report() == before


@pytest.mark.parametrize(
    "source,member,facet,omitted",
    (
        (
            Source.METHOD_PARAMETER,
            {"kind": "parameter", "operation_position": 1, "position": 0, "name": "item"},
            "type",
            (Facet.PARAMETER_TYPE,),
        ),
        (
            Source.METHOD_RESULT,
            {"kind": "operation", "position": 1, "name": "inspect"},
            "result",
            (Facet.RESULT, Facet.RESULT_TYPE),
        ),
    ),
)
def test_second_method_omission_is_local(
    factory: Factory,
    tmp_path: Path,
    source: Source,
    member: dict[str, JsonValue],
    facet: str,
    omitted: tuple[Facet, ...],
) -> None:
    project = factory.project(tmp_path, document=Document.METHODS_CLASS, source=source)
    omission = {
        "coordinate": {
            "diagram_id": project.classes["id"],
            "diagram_revision": project.classes["revision"],
            "class_element_id": "example-service",
            "member": member,
            "facet": facet,
        },
        "reason": "Example unconstrained second operation facet.",
    }
    project.accept(project.publish([{**project.unit, "omitted_facets": [omission]}]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS
    assert {item["coordinate"]["facet"] for item in comparison["scope"]["omitted_assertions"]} == set(omitted)
    assert all(item["omission"] == omission for item in comparison["scope"]["omitted_assertions"])
    first = [
        item
        for item in comparison["receipts"]
        if item["assertion_reference"]["kind"] == "method" and item["assertion_reference"]["position"] == 0
    ]
    assert len(first) == 5
    assert all(item["status"] == "verified" for item in first)
    second = [
        item
        for item in comparison["receipts"]
        if item["assertion_reference"]["kind"] == "method" and item["assertion_reference"]["position"] == 1
    ]
    assert len(second) == 5 - len(omitted)
    assert all(item["coordinate"]["facet"] not in omitted for item in second)
