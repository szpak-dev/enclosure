from copy import deepcopy
from http import HTTPStatus

import pytest

from ..fixtures import Authoring, Document, Factory

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "attack", ("duplicate", "primitive", "constructor", "unknown_identity", "tree", "unknown_model")
)
def test_invalid_binding_preserves_context(authoring: Authoring, attack: str) -> None:
    diagram = authoring.classes()
    tree = authoring.tree("service.py")
    context = authoring.context()
    request = {
        "expected_context_revision": context["revision"],
        "model_revision": authoring.model["revision"],
        "bindings": deepcopy(context["bindings"]),
    }
    if attack == "duplicate":
        request["bindings"] *= 2
    elif attack == "primitive":
        request["bindings"][0]["identity"] = {"namespace": "uml.core", "key": "String"}
    elif attack == "constructor":
        request["bindings"][0]["identity"] = {"namespace": "uml.core", "key": "Sequence"}
    elif attack == "unknown_identity":
        request["bindings"][0]["identity"]["key"] = "ExampleUnknown"
    elif attack == "tree":
        request["bindings"][0]["diagram_id"] = tree["id"]
    else:
        request["model_revision"] = "example-unknown"
    url = f"/api/diagram-sets/{authoring.diagram_set_id}/authoring-model"
    authoring.api.put(url, request, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.context() == context
    assert authoring.diagram(diagram["id"]) == diagram
    recovered = authoring.api.put(
        url,
        {
            "expected_context_revision": context["revision"],
            "model_revision": authoring.model["revision"],
            "bindings": context["bindings"],
        },
    )
    assert recovered == context


def test_model_replacement_preserves_old_content(authoring: Authoring) -> None:
    diagram = authoring.classes()
    before = authoring.context()
    model = authoring.api.post("/api/diagrams/universal-models", authoring.documents.read(Document.LARGE_MODEL))
    current = authoring.api.put(
        f"/api/diagram-sets/{authoring.diagram_set_id}/authoring-model",
        {
            "expected_context_revision": before["revision"],
            "model_revision": model["revision"],
            "bindings": before["bindings"],
        },
    )
    assert current["model"] == model
    assert current["revision"] != before["revision"]
    assert authoring.diagram(diagram["id"]) == diagram


def test_stale_context_is_rejected(authoring: Authoring) -> None:
    before = authoring.context()
    authoring.classes()
    current = authoring.context()
    authoring.api.put(
        f"/api/diagram-sets/{authoring.diagram_set_id}/authoring-model",
        {
            "expected_context_revision": before["revision"],
            "model_revision": authoring.model["revision"],
            "bindings": [],
        },
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    assert authoring.context() == current


def test_foreign_diagram_is_rejected(authoring: Authoring, factory: Factory) -> None:
    foreign = factory.authoring().empty()
    before = authoring.context()
    authoring.api.put(
        f"/api/diagram-sets/{authoring.diagram_set_id}/authoring-model",
        {
            "expected_context_revision": before["revision"],
            "model_revision": authoring.model["revision"],
            "bindings": [
                {
                    "diagram_id": foreign["id"],
                    "class_element_id": "example-service",
                    "identity": {"namespace": "example", "key": "ExampleService"},
                }
            ],
        },
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    assert authoring.context() == before
