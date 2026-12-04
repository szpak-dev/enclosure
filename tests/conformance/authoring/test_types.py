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
def test_invalid_type_batch_recovers(authoring: Authoring, attack: str) -> None:
    seed = authoring.documents.attack("class", attack)
    diagram = authoring.empty()
    authoring.bind(
        [
            {"diagram_id": diagram["id"], "class_element_id": item["element_id"], "identity": item["identity"]}
            for item in seed["classes"]
        ]
    )
    authoring.apply(diagram, seed["commands"], HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.diagram(diagram["id"]) == diagram
    authoring.apply(diagram, authoring.documents.read(Document.CLASS)["commands"])
    assert authoring.diagram(diagram["id"])["revision"] > diagram["revision"]


@pytest.mark.parametrize("document", (Document.CLASS, Document.NESTED_CLASS, Document.VOID_CLASS))
def test_bound_types_survive_readback(authoring: Authoring, document: Document) -> None:
    diagram = authoring.classes(document)
    assert authoring.diagram(diagram["id"]) == diagram
    assert authoring.context()["bindings"][0]["diagram_id"] == diagram["id"]
