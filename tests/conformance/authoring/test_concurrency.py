from http import HTTPMethod, HTTPStatus

import pytest

from ..fixtures import Authoring, concurrent_posts

pytestmark = pytest.mark.django_db(transaction=True)


def test_context_replacements_have_one_winner(authoring: Authoring) -> None:
    diagrams = (authoring.empty(), authoring.empty())
    before = authoring.context()
    bodies = tuple(
        {
            "expected_context_revision": before["revision"],
            "model_revision": authoring.model["revision"],
            "bindings": [
                {
                    "diagram_id": diagram["id"],
                    "class_element_id": "example-service",
                    "identity": {"namespace": "example", "key": "ExampleService"},
                }
            ],
        }
        for diagram in diagrams
    )
    url = f"/api/diagram-sets/{authoring.diagram_set_id}/authoring-model"
    responses = concurrent_posts(url, bodies, HTTPMethod.PUT)
    assert sorted(response.status_code for response in responses) == [200, 422]
    winner = next(response.json() for response in responses if response.status_code == 200)
    loser = next(body for body, response in zip(bodies, responses, strict=True) if response.status_code == 422)
    assert authoring.context() == winner
    assert len(winner["bindings"]) == 1
    loser["expected_context_revision"] = winner["revision"]
    recovered = authoring.api.put(url, loser)
    assert recovered["bindings"] == loser["bindings"]
    assert authoring.context() == recovered


def test_initialization_has_one_winner(authoring: Authoring) -> None:
    diagram_set = authoring.api.post(
        "/api/diagram-sets", {"title": "Example concurrent initialization", "description": "Example context."}
    )
    url = f"/api/diagram-sets/{diagram_set['id']}/authoring-model"
    body = {"model_revision": authoring.model["revision"], "bindings": []}
    responses = concurrent_posts(url, (body, body))
    assert sorted(response.status_code for response in responses) == [201, 422]
    winner = next(response.json() for response in responses if response.status_code == HTTPStatus.CREATED)
    assert authoring.api.get(url) == winner
