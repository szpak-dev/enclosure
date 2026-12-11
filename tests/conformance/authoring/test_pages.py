import json
from http import HTTPStatus

import pytest

from ..fixtures import Authoring, Document, Factory

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("query", ("offset=-1", "limit=0", "limit=4097", "offset=999999"))
def test_invalid_model_page_bounds(authoring: Authoring, query: str) -> None:
    authoring.api.get(
        f"/api/diagrams/universal-models/{authoring.model['revision']}?{query}", HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert authoring.context()["model"] == authoring.model


def test_model_pages_reconstruct_exactly(factory: Factory) -> None:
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


def test_context_page_revision_pin(authoring: Authoring) -> None:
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
