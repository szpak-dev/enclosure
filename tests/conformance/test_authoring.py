import json
from http import HTTPStatus

import pytest

from .fixtures import Authoring, Document, Factory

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
def test_invalid_models_are_rejected_without_changing_published_content(authoring: Authoring, attack: str) -> None:
    authoring.api.post(
        "/api/diagrams/universal-models", authoring.documents.attack("model", attack), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    page = authoring.api.get(f"/api/diagrams/universal-models/{authoring.model['revision']}?limit=4096")
    expected = json.dumps(authoring.model, ensure_ascii=False, separators=(",", ":"))
    assert page["content"] == expected[: page["limit"]]
    assert authoring.context()["model"] == authoring.model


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
def test_invalid_type_batch_is_atomic_and_valid_retry_recovers(authoring: Authoring, attack: str) -> None:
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


def test_unbound_class_cannot_be_created(authoring: Authoring) -> None:
    diagram = authoring.empty()
    authoring.apply(diagram, authoring.documents.read(Document.CLASS)["commands"], HTTPStatus.UNPROCESSABLE_ENTITY)
    assert authoring.diagram(diagram["id"]) == diagram


def test_generic_batch_cannot_bypass_authoring(authoring: Authoring) -> None:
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


def test_stale_context_cannot_overwrite_accepted_bindings(authoring: Authoring) -> None:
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


@pytest.mark.parametrize("query", ("offset=-1", "limit=0", "limit=4097", "offset=999999"))
def test_invalid_page_bounds_do_not_change_model(authoring: Authoring, query: str) -> None:
    authoring.api.get(
        f"/api/diagrams/universal-models/{authoring.model['revision']}?{query}", HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert authoring.context()["model"] == authoring.model


@pytest.mark.parametrize("document", (Document.CLASS, Document.NESTED_CLASS, Document.VOID_CLASS))
def test_bound_class_types_survive_public_readback(authoring: Authoring, document: Document) -> None:
    diagram = authoring.classes(document)
    assert authoring.diagram(diagram["id"]) == diagram
    assert authoring.context()["bindings"][0]["diagram_id"] == diagram["id"]


def test_large_model_pages_can_resume_and_reconstruct_exact_content(factory: Factory) -> None:
    authoring = factory.authoring(Document.LARGE_MODEL)
    url = f"/api/diagrams/universal-models/{authoring.model['revision']}"
    chunks = []
    offset = 0
    while True:
        page = authoring.api.get(f"{url}?offset={offset}&limit=257")
        assert len(page["content"]) <= 257
        assert page["offset"] == offset
        assert page["revision"] == authoring.model["revision"]
        assert authoring.api.get(f"{url}?offset={offset}&limit=257") == page
        chunks.append(page["content"])
        offset = page["next_offset"]
        if not page["has_more"]:
            break
    assert json.loads("".join(chunks)) == authoring.model
    assert offset == page["total_characters"]
    final = authoring.api.get(f"{url}?offset={offset}&limit=257")
    assert final["content"] == ""
    assert final["has_more"] is False


def test_context_pages_reject_stale_revision_then_recover(authoring: Authoring) -> None:
    context = authoring.context()
    url = f"/api/diagram-sets/{authoring.diagram_set_id}/authoring-model/content"
    first = authoring.api.get(f"{url}?expected_revision={context['revision']}&limit=31")
    authoring.classes()
    authoring.api.get(
        f"{url}?expected_revision={context['revision']}&offset={first['next_offset']}&limit=31",
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    current = authoring.context()
    chunks = []
    offset = 0
    while True:
        page = authoring.api.get(f"{url}?expected_revision={current['revision']}&offset={offset}&limit=4096")
        chunks.append(page["content"])
        offset = page["next_offset"]
        if not page["has_more"]:
            break
    assert json.loads("".join(chunks)) == current


def test_late_command_failure_rolls_back_the_entire_batch(authoring: Authoring) -> None:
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


def test_stale_editor_cannot_overwrite_a_committed_batch(authoring: Authoring) -> None:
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


def test_foreign_diagram_cannot_be_bound_to_another_set(authoring: Authoring, factory: Factory) -> None:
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


def test_publishing_identical_model_is_idempotent(authoring: Authoring) -> None:
    repeated = authoring.api.post("/api/diagrams/universal-models", authoring.documents.read(Document.MODEL))
    assert repeated == authoring.model
