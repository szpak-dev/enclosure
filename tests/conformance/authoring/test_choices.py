from copy import deepcopy
from http import HTTPStatus

import pytest

from ..choice_fixture import ChoiceDocuments
from ..fixtures import Document, Factory

pytestmark = pytest.mark.django_db


def test_choice_model_requires_distinct_registered_concrete_alternatives(factory: Factory) -> None:
    url = "/api/diagrams/universal-models"
    model = ChoiceDocuments().read(Document.MODEL)
    names = {t["name"]: t["identity"] for t in model["types"]}
    for alternatives in (
        [names["String"]],
        [names["String"], names["String"]],
        [names["String"], {"namespace": "example", "key": "Missing"}],
        [names["String"], names["TextOrFlag"]],
        [names["String"], names["Sequence"]],
        [names["String"], names["Element"]],
        [names["String"], names["Box"]],
    ):
        invalid = deepcopy(model)
        choice = next(t for t in invalid["types"] if t["name"] == "TextOrFlag")
        choice["alternatives"] = alternatives
        factory.api.post(url, invalid, HTTPStatus.UNPROCESSABLE_ENTITY)
    without_constructor = {**model, "types": [t for t in model["types"] if t["name"] != "Choice"]}
    factory.api.post(url, without_constructor, HTTPStatus.UNPROCESSABLE_ENTITY)
    accepted = factory.api.post(url, model)
    choice = next(t for t in model["types"] if t["name"] == "TextOrFlag")
    choice["alternatives"].reverse()
    assert factory.api.post(url, model) == accepted


def test_invalid_inline_choices_leave_the_previous_revision_untouched(factory: Factory) -> None:
    author = Factory(factory.api, ChoiceDocuments()).authoring()
    diagram = author.classes(Document.PROPERTY_CLASS)
    seed = author.documents.read(Document.CHOICE_CLASS)["commands"][0]["arguments"]
    for alternatives in (("String", "String"), ("TextOrFlag", "Boolean")):
        attributes = deepcopy(seed["attributes"])
        attributes[0]["type"] = {
            "name": "Choice",
            "arguments": [{"name": name, "arguments": []} for name in alternatives],
        }
        author.apply(
            diagram,
            [
                {
                    "operation": "update_element",
                    "arguments": {"kind": "class", "id": seed["id"], "changes": {"attributes": attributes}},
                }
            ],
            HTTPStatus.UNPROCESSABLE_ENTITY,
        )
        assert author.diagram(diagram["id"]) == diagram
    author.apply(
        diagram,
        [
            {
                "operation": "update_element",
                "arguments": {"kind": "class", "id": seed["id"], "changes": {"attributes": seed["attributes"]}},
            }
        ],
    )
    assert author.diagram(diagram["id"])["revision"] == diagram["revision"] + 1
