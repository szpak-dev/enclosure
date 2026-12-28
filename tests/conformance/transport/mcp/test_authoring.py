import asyncio
import json

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ...fixtures import Document, Documents

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_mcp_authoring_receipts_stay_compact_and_pages_recover_the_model(public_server: str) -> None:
    documents = Documents()
    model = documents.read(Document.LARGE_MODEL)

    async def exercise() -> None:
        async with (
            httpx2.AsyncClient(timeout=30) as http,
            streamable_http_client(public_server + "/mcp", http_client=http) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            published = await session.call_tool("publish_universal_model", model)
            assert not published.is_error, published
            receipt = published.structured_content["data"]
            assert set(receipt) == {"revision", "type_count"}
            assert receipt["type_count"] == len(model["types"])
            assert len(published.model_dump_json()) < 4096
            revision = receipt["revision"]
            offset = 0
            chunks = []
            while True:
                result = await session.call_tool(
                    "read_universal_model_content", {"revision": revision, "offset": offset, "limit": 1024}
                )
                assert not result.is_error, result
                page = result.structured_content["data"]
                assert page["revision"] == revision
                assert page["offset"] == offset
                assert len(page["content"]) <= 1024
                chunks.append(page["content"])
                offset = page["next_offset"]
                if not page["has_more"]:
                    break
            restored = json.loads("".join(chunks))
            canonical_chunks = []
            canonical_offset = 0
            while True:
                response = await http.get(
                    f"{public_server}/api/diagrams/universal-models/{revision}",
                    params={"offset": canonical_offset, "limit": 4096},
                )
                assert response.status_code == 200
                canonical_page = response.json()
                canonical_chunks.append(canonical_page["content"])
                canonical_offset = canonical_page["next_offset"]
                if not canonical_page["has_more"]:
                    break
            assert restored == json.loads("".join(canonical_chunks))
            assert sorted(
                restored["types"], key=lambda item: (item["identity"]["namespace"], item["identity"]["key"])
            ) == sorted(model["types"], key=lambda item: (item["identity"]["namespace"], item["identity"]["key"]))
            rejected = await session.call_tool(
                "read_universal_model_content", {"revision": revision, "offset": -1, "limit": 1024}
            )
            assert rejected.is_error
            recovered = await session.call_tool(
                "read_universal_model_content", {"revision": revision, "offset": 0, "limit": 1024}
            )
            assert not recovered.is_error
            assert recovered.structured_content["data"]["content"] == chunks[0]

    asyncio.run(exercise())


def test_mcp_context_receipts_and_unicode_pages_are_revision_pinned(public_server: str) -> None:
    model = Documents().read(Document.MODEL)

    async def exercise() -> None:
        async with (
            httpx2.AsyncClient(timeout=30, base_url=public_server) as http,
            streamable_http_client(public_server + "/mcp", http_client=http) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            published = await session.call_tool("publish_universal_model", model)
            assert not published.is_error
            model_revision = published.structured_content["data"]["revision"]
            created = await http.post(
                "/api/diagram-sets", json={"title": "Example Unicode", "description": "Example context."}
            )
            assert created.status_code == 201
            diagram_set_id = created.json()["id"]
            initialized = await session.call_tool(
                "initialize_authoring_model",
                {"diagram_set_id": diagram_set_id, "model_revision": model_revision, "bindings": []},
            )
            assert not initialized.is_error, initialized
            receipt = initialized.structured_content["data"]
            assert set(receipt) == {"revision", "model_revision", "binding_count"}
            assert receipt["binding_count"] == 0
            diagram = await http.post(
                f"/api/diagram-sets/{diagram_set_id}/diagrams", json={"title": "Example żółć", "kind": "classDiagram"}
            )
            assert diagram.status_code == 201
            bound = await session.call_tool(
                "bind_authoring_model",
                {
                    "diagram_set_id": diagram_set_id,
                    "expected_context_revision": receipt["revision"],
                    "model_revision": model_revision,
                    "bindings": [
                        {
                            "diagram_id": diagram.json()["id"],
                            "class_element_id": "example-żółć",
                            "identity": {"namespace": "example", "key": "ExampleService"},
                        }
                    ],
                },
            )
            assert not bound.is_error, bound
            current = bound.structured_content["data"]
            assert set(current) == {"revision", "model_revision", "binding_count"}
            assert current["binding_count"] == 1
            stale = await session.call_tool(
                "read_authoring_context_content",
                {"diagram_set_id": diagram_set_id, "expected_revision": receipt["revision"], "offset": 0, "limit": 31},
            )
            assert stale.is_error
            chunks = []
            offset = 0
            while True:
                result = await session.call_tool(
                    "read_authoring_context_content",
                    {
                        "diagram_set_id": diagram_set_id,
                        "expected_revision": current["revision"],
                        "offset": offset,
                        "limit": 127,
                    },
                )
                assert not result.is_error, result
                page = result.structured_content["data"]
                assert len(page["content"]) <= 127
                chunks.append(page["content"])
                offset = page["next_offset"]
                if not page["has_more"]:
                    break
            restored = json.loads("".join(chunks))
            complete = await http.get(f"/api/diagram-sets/{diagram_set_id}/authoring-model")
            assert complete.status_code == 200
            assert restored == complete.json()
            assert restored["bindings"][0]["class_element_id"] == "example-żółć"
            context = await session.call_tool("get_authoring_context", {"diagram_set_id": diagram_set_id})
            assert not context.is_error
            assert context.structured_content["data"] == current

    asyncio.run(exercise())
