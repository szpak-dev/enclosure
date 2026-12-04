import json
from http import HTTPStatus

import pytest

from ..fixtures import Authoring, Document

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "attack",
    (
        "duplicate_identity",
        "duplicate_name",
        "missing_core",
        "altered_core",
        "invalid_name",
        "unknown_parameter",
        "wrong_nominal_arity",
        "wrong_primitive_arity",
        "extra_core",
    ),
)
def test_invalid_model_is_atomic(authoring: Authoring, attack: str) -> None:
    authoring.api.post(
        "/api/diagrams/universal-models", authoring.documents.attack("model", attack), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    page = authoring.api.get(f"/api/diagrams/universal-models/{authoring.model['revision']}?limit=4096")
    expected = json.dumps(authoring.model, ensure_ascii=False, separators=(",", ":"))
    assert page["content"] == expected[: page["limit"]]
    assert authoring.context()["model"] == authoring.model


def test_model_publication_is_idempotent(authoring: Authoring) -> None:
    repeated = authoring.api.post("/api/diagrams/universal-models", authoring.documents.read(Document.MODEL))
    assert repeated == authoring.model
