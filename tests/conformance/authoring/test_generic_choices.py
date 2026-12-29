from http import HTTPStatus

import pytest

from ..choice_fixture import ChoiceDocuments
from ..fixtures import Document, Factory

pytestmark = pytest.mark.django_db


def test_inline_choices_require_distinct_complete_alternatives(factory: Factory) -> None:
    author = Factory(factory.api, ChoiceDocuments()).authoring()
    diagram = author.classes(Document.PROPERTY_CLASS)
    seed = author.documents.read(Document.GENERIC_CHOICE_CLASS)["commands"][0]["arguments"]
    choice = seed["attributes"][0]["type"]
    sequence, other = choice["arguments"]
    parameter = {"name": "Element", "arguments": []}
    for invalid in (
        sequence,
        choice,
        parameter,
        {"name": "Box", "arguments": []},
        {"name": "Box", "arguments": [parameter]},
        {"name": "Sequence", "arguments": []},
        {"name": "Sequence", "arguments": [sequence, other]},
        {"name": "Sequence", "arguments": [{"name": "Missing", "arguments": []}]},
        {"name": "Sequence", "arguments": [{"name": "Void", "arguments": []}]},
    ):
        alternative = {"name": "Choice", "arguments": [sequence, invalid]}
        changes = {"attributes": [{"name": "value", "type": alternative}]}
        arguments = {"kind": "class", "id": seed["id"], "changes": changes}
        author.apply(
            diagram, [{"operation": "update_element", "arguments": arguments}], HTTPStatus.UNPROCESSABLE_ENTITY
        )
        assert author.diagram(diagram["id"]) == diagram

    box = {"name": "Box", "arguments": [other]}
    changes = {"attributes": [{"name": "value", "type": {"name": "Choice", "arguments": [sequence, box]}}]}
    arguments = {"kind": "class", "id": seed["id"], "changes": changes}
    author.apply(diagram, [{"operation": "update_element", "arguments": arguments}])
    assert author.diagram(diagram["id"])["revision"] == diagram["revision"] + 1
