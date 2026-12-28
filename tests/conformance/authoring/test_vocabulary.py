from http import HTTPStatus

import pytest

from ..fixtures import Document, Documents, Factory

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("attack", ("missing", "unknown", "v1", "no-choice", "no-callable", "zero", "bounded"))
def test_invalid_vocabulary_cannot_replace_the_bound_model(factory: Factory, attack: str) -> None:
    authoring = factory.authoring()
    before = authoring.context()
    candidate = Documents(vocabulary="v2").read(Document.MODEL)
    constructor = next(item for item in candidate["types"] if item["name"] == "Callable")
    if attack == "missing":
        del candidate["vocabulary_revision"]
    elif attack in ("unknown", "v1"):
        candidate["vocabulary_revision"] = attack
    elif attack == "no-callable":
        candidate["types"].remove(constructor)
    elif attack == "no-choice":
        candidate["types"] = [item for item in candidate["types"] if item["name"] not in ("Choice", "TextOrFlag")]
    elif attack == "zero":
        constructor["arity"]["minimum"] = 0
    else:
        constructor["arity"]["maximum"] = {"kind": "finite", "value": 2}
    factory.api.post("/api/diagrams/universal-models", candidate, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.context() == before


def test_new_vocabulary_preserves_canonical_v1_and_distinct_v2_revisions(factory: Factory) -> None:
    url = "/api/diagrams/universal-models"
    old = factory.api.post(url, factory.documents.read(Document.MODEL))
    assert old["revision"] == "28753583f975f2993010e8a834b97a1dc01d61788cf9e23b4ae28dd08ab7cc86"
    assert "vocabulary_revision" not in old
    model = Documents(vocabulary="v2").read(Document.MODEL)
    current = factory.api.post(url, model)
    assert current["vocabulary_revision"] == "v2"
    assert old["revision"] != current["revision"]
    model["types"].reverse()
    assert factory.api.post(url, model) == current
    assert factory.api.post(url, factory.documents.read(Document.MODEL)) == old
