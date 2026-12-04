from http import HTTPStatus

import pytest

from ..fixtures import Authoring, Document

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "attack",
    (
        "literal",
        "array_syntax",
        "union_syntax",
        "unknown_type",
        "source_alias",
        "scalar_arguments",
        "sequence_arity",
        "nested_arity",
        "void_arguments",
    ),
)
def test_single_command_preserves_typed_contract(authoring: Authoring, attack: str) -> None:
    diagram = authoring.classes()
    context = authoring.context()
    invalid = authoring.documents.attack("class", attack)["commands"][0]["arguments"]
    url = f"/api/diagrams/{diagram['id']}/commands"
    command = {
        "expected_revision": diagram["revision"],
        "operation": "update_element",
        "arguments": {
            "id": "example-service",
            "kind": "class",
            "changes": {"attributes": invalid["attributes"], "methods": invalid["methods"]},
        },
    }
    authoring.api.post(url, command, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.diagram(diagram["id"]) == diagram
    assert authoring.context() == context
    valid = authoring.documents.read(Document.CLASS)["commands"][0]["arguments"]
    command["arguments"]["changes"] = {"attributes": valid["attributes"], "methods": valid["methods"]}
    updated = authoring.api.post(url, command, HTTPStatus.OK)
    assert updated["revision"] == diagram["revision"] + 1
    assert updated["snapshot"] == diagram["snapshot"]
    assert authoring.context() == context


def test_unbound_class_is_rejected(authoring: Authoring) -> None:
    diagram = authoring.empty()
    authoring.apply(diagram, authoring.documents.read(Document.CLASS)["commands"], HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.diagram(diagram["id"]) == diagram


def test_generic_batch_cannot_bypass_binding(authoring: Authoring) -> None:
    url = f"/api/diagram-sets/{authoring.diagram_set_id}/diagrams"
    before = authoring.api.get(url)
    authoring.api.post(
        f"/api/diagram-sets/{authoring.diagram_set_id}/diagram-batches",
        {
            "title": "Example bypass",
            "kind": "classDiagram",
            "commands": authoring.documents.read(Document.CLASS)["commands"],
        },
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    assert authoring.api.get(url) == before


def test_late_failure_rolls_back_batch(authoring: Authoring) -> None:
    seed = authoring.documents.read(Document.CLASS)
    diagram = authoring.empty()
    authoring.bind(
        [
            {"diagram_id": diagram["id"], "class_element_id": item["element_id"], "identity": item["identity"]}
            for item in seed["classes"]
        ]
    )
    authoring.apply(diagram, seed["commands"] + seed["commands"], HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.diagram(diagram["id"]) == diagram
    authoring.apply(diagram, seed["commands"])
    assert authoring.diagram(diagram["id"])["revision"] == diagram["revision"] + 1


def test_stale_batch_is_rejected(authoring: Authoring) -> None:
    seed = authoring.documents.read(Document.CLASS)
    diagram = authoring.empty()
    authoring.bind(
        [
            {"diagram_id": diagram["id"], "class_element_id": item["element_id"], "identity": item["identity"]}
            for item in seed["classes"]
        ]
    )
    authoring.apply(diagram, seed["commands"])
    current = authoring.diagram(diagram["id"])
    authoring.apply(diagram, seed["commands"], HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.diagram(diagram["id"]) == current
