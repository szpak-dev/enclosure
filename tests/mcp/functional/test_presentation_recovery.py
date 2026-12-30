import asyncio
import json
from pathlib import Path

import pytest
from django.test import Client
from mcp.types import CallToolResult

from tests.guidance_reviews import approve_guidance
from tests.projects.api.support import discover, python_project, registration

from .test_runtime import ConfiguredApplication, PublicMcpClient

pytestmark = pytest.mark.django_db


def assert_bounded(result: CallToolResult) -> None:
    assert len(result.content[0].text.encode("utf-8")) <= 16_384
    assert len(json.dumps(result.structured_content).encode("utf-8")) <= 8_192


async def read_oversized_diagram_set_page() -> tuple[CallToolResult, CallToolResult, CallToolResult]:
    client = PublicMcpClient(ConfiguredApplication())
    async with client.session() as (session, _):
        await session.initialize()
        for index in range(25):
            created = await session.call_tool(
                "create_diagram_set",
                {
                    "title": f"Example diagram set {index:02d}",
                    "description": f"Example diagram set {index:02d}: " + "detail " * 80,
                },
            )
            assert created.is_error is False

        page = await session.call_tool("find_diagram_sets", {"offset": 0, "limit": 25})
        retry = page.structured_content["follow_ups"][0]
        retried = await session.call_tool(retry["operation_id"], retry["arguments"])
        final_retry = retried.structured_content["follow_ups"][0]
        final = await session.call_tool(final_retry["operation_id"], final_retry["arguments"])
        return page, retried, final


async def create_oversized_record() -> tuple[CallToolResult, CallToolResult]:
    client = PublicMcpClient(ConfiguredApplication())
    async with client.session() as (session, _):
        await session.initialize()
        tag = await session.call_tool("create_record_tag", {"name": "Example recovery tag"})
        category = await session.call_tool(
            "create_record_category",
            {
                "title": "Example recovery category",
                "content_schema": {"type": "object"},
            },
        )
        created = await session.call_tool(
            "create_record",
            {
                "title": "Example recovery record",
                "content": {f"detail_{index:02d}": "value " * 75 for index in range(14)},
                "category_id": category.structured_content["data"]["id"],
                "tag_ids": [tag.structured_content["data"]["id"]],
                "resources": [
                    {
                        "path": f"examples/resource_{index:02d}.py",
                        "language": "python",
                        "content": f"example_{index} = True\n",
                    }
                    for index in range(16)
                ],
            },
        )
        verified = await session.call_tool(
            "get_record",
            {"record_id": created.structured_content["data"]["id"]},
        )
        return created, verified


@pytest.mark.django_db(transaction=True)
def test_oversized_collection_returns_a_prefix_and_same_offset_retry() -> None:
    page, retried, final = asyncio.run(read_oversized_diagram_set_page())

    assert page.is_error is False
    assert page.structured_content["status"] == "incomplete"
    data = page.structured_content["data"]
    assert data["reason"] == "presentation_budget_exceeded"
    assert data["offset"] == 0
    assert data["requested_limit"] == 25
    assert data["retry_limit"] == 12
    assert data["count"] == 25
    assert data["returned_count"] == len(data["items"])
    assert 0 < data["returned_count"] < data["count"]
    assert len({item["id"] for item in data["items"]}) == data["returned_count"]
    assert all(item["title"].startswith("Example diagram set ") for item in data["items"])
    assert page.structured_content["follow_ups"] == [
        {
            "operation_id": "find_diagram_sets",
            "arguments": {"offset": 0, "limit": 12},
        }
    ]
    assert_bounded(page)

    assert retried.is_error is False
    assert retried.structured_content["status"] == "incomplete"
    assert retried.structured_content["data"]["requested_limit"] == 12
    assert retried.structured_content["data"]["retry_limit"] == 6
    assert retried.structured_content["follow_ups"] == [
        {
            "operation_id": "find_diagram_sets",
            "arguments": {"offset": 0, "limit": 6},
        }
    ]
    assert_bounded(retried)

    assert final.is_error is False
    assert final.structured_content["status"] == "ok"
    assert final.structured_content["data"]["count"] == 6
    assert_bounded(final)


@pytest.mark.django_db(transaction=True)
def test_oversized_mutation_stays_compact_and_recoverable() -> None:
    created, verified = asyncio.run(create_oversized_record())

    assert created.is_error is False
    assert created.structured_content["status"] == "ok"
    data = created.structured_content["data"]
    assert data["id"]
    assert data["content_revision"]
    assert data["resources_revision"]
    assert data["resource_count"] == 16
    assert "content" not in data
    assert "resources" not in data
    assert created.structured_content["follow_ups"] == [
        {"operation_id": "find_record_versions", "arguments": {"record_id": data["id"]}},
        {"operation_id": "get_record", "arguments": {"record_id": data["id"]}},
    ]
    assert_bounded(created)

    assert verified.is_error is False
    assert verified.structured_content["status"] == "ok"
    assert verified.structured_content["data"]["id"] == data["id"]
    assert "content" not in verified.structured_content["data"]
    assert "resources" not in verified.structured_content["data"]
    assert {follow_up["operation_id"] for follow_up in verified.structured_content["follow_ups"]} == {
        "read_record_content",
        "read_record_resource_manifests",
        "find_record_versions",
    }
    assert_bounded(verified)


@pytest.mark.django_db(transaction=True)
def test_document_follow_up_uses_the_presentation_budget_and_reconstructs_exact_content() -> None:
    source = "example_value = 'bounded document content'\n" * 240

    async def exercise() -> tuple[CallToolResult, CallToolResult, list[CallToolResult]]:
        client = PublicMcpClient(ConfiguredApplication())
        async with client.session() as (session, http_client):
            await session.initialize()
            category = await session.call_tool(
                "create_record_category",
                {"title": "Example document category", "content_schema": {"type": "object"}},
            )
            tag = await session.call_tool("create_record_tag", {"name": "Example document tag"})
            created = await session.call_tool(
                "create_record",
                {
                    "title": "Example document record",
                    "content": {},
                    "category_id": category.structured_content["data"]["id"],
                    "tag_ids": [tag.structured_content["data"]["id"]],
                    "resources": [
                        {
                            "path": "examples/document.py",
                            "language": "python",
                            "content": "example_value = True\n",
                        }
                    ],
                },
            )
            assert created.is_error is False, json.dumps(created.structured_content, indent=2)
            assert created.structured_content["status"] == "ok", json.dumps(created.structured_content, indent=2)
            record_id = created.structured_content["data"]["id"]
            url = f"/api/records/{record_id}"
            draft = {
                "expected_revision": created.structured_content["data"]["revision"],
                "title": "Example document record",
                "content": {},
                "category_id": category.structured_content["data"]["id"],
                "tag_ids": [tag.structured_content["data"]["id"]],
                "resources": [
                    {
                        "path": "examples/document.py",
                        "language": "python",
                        "content": source,
                    }
                ],
            }
            preview = await http_client.post(url + "/update-preview", json=draft)
            assert preview.status_code == 200
            updated = await http_client.put(url, json={**draft, "receipt": preview.json()["receipt"]})
            assert updated.status_code == 200
            record = await session.call_tool("get_record", {"record_id": record_id})
            manifest_follow_up = next(
                follow_up
                for follow_up in record.structured_content["follow_ups"]
                if follow_up["operation_id"] == "read_record_resource_manifests"
            )
            manifests = await session.call_tool(
                manifest_follow_up["operation_id"],
                manifest_follow_up["arguments"],
            )
            follow_up = next(
                follow_up
                for follow_up in manifests.structured_content["follow_ups"]
                if follow_up["operation_id"] == "read_record_resource"
            )
            pages = []
            while follow_up:
                page = await session.call_tool(follow_up["operation_id"], follow_up["arguments"])
                pages.append(page)
                follow_up = page.structured_content["follow_ups"]
                follow_up = follow_up[0] if follow_up else None
            return record, manifests, pages

    record, manifests, pages = asyncio.run(exercise())

    initial = next(
        follow_up
        for follow_up in record.structured_content["follow_ups"]
        if follow_up["operation_id"] == "read_record_resource_manifests"
    )
    assert initial["arguments"]["record_id"] == record.structured_content["data"]["id"]
    assert initial["arguments"]["expected_revision"]
    assert manifests.structured_content["data"]["items"][0]["path"] == "examples/document.py"
    assert all(page.is_error is False for page in pages)
    assert pages[0].structured_content["status"] == "incomplete"
    assert pages[0].structured_content["data"]["reason"] == "presentation_budget_exceeded"
    content_pages = [page for page in pages if page.structured_content["status"] == "ok"]
    assert "".join(page.structured_content["data"]["content"] for page in content_pages) == source
    assert content_pages[0].structured_content["data"]["offset"] == 0
    assert all(
        current.structured_content["data"]["next_offset"] == following.structured_content["data"]["offset"]
        for current, following in zip(content_pages, content_pages[1:], strict=False)
    )
    assert content_pages[-1].structured_content["data"]["has_more"] is False
    for page in pages:
        assert_bounded(page)


@pytest.mark.django_db(transaction=True)
def test_oversized_review_has_a_bounded_browser_destination_without_a_retry_loop() -> None:
    async def review() -> tuple[CallToolResult, CallToolResult]:
        client = PublicMcpClient(ConfiguredApplication())
        async with client.session() as (session, _):
            await session.initialize()
            tag = await session.call_tool("create_record_tag", {"name": "Example review tag"})
            category = await session.call_tool(
                "create_record_category", {"title": "Example review category", "content_schema": {"type": "object"}}
            )
            draft = {
                "title": "Example review",
                "category_id": category.structured_content["data"]["id"],
                "tag_ids": [tag.structured_content["data"]["id"]],
                "content": {},
                "resources": [],
            }
            saved = await session.call_tool("create_record", draft)
            data = saved.structured_content["data"]
            preview = await session.call_tool(
                "preview_record_update",
                {
                    **draft,
                    "record_id": data["id"],
                    "expected_revision": data["revision"],
                    "content": {"example": "example " * 2048},
                },
            )
            detail = await session.call_tool(
                "get_guidance_review", {"approval_request_id": preview.structured_content["data"]["receipt"]}
            )
            return preview, detail

    for result in asyncio.run(review()):
        assert_bounded(result)
        assert result.structured_content["status"] == "incomplete"
        data = result.structured_content["data"]
        assert data["reason"] == "preview_ready"
        assert data["browser"] == "#/siren/security/approval-requests/guidance-reviews/" + data["receipt"]
        assert not result.structured_content["follow_ups"]


@pytest.mark.django_db(transaction=True)
def test_guidance_markdown_overflow_requires_bounded_reads(tmp_path: Path) -> None:
    (tmp_path / "uv.lock").write_text("", encoding="utf-8")
    (tmp_path / "example_app.py").write_text(
        (Path(__file__).parents[2] / "fixtures/source/example_application.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    rest, result = asyncio.run(
        PublicMcpClient(ConfiguredApplication()).workspace_context(
            tmp_path, {"summary": "Example guidance", "guidance": ["例" * 5700]}
        )
    )
    assert rest.json()["readiness"] == "ready"
    assert_bounded(result)
    assert result.structured_content["status"] == "incomplete"
    assert result.structured_content["data"]["reason"] == "presentation_budget_exceeded"
    assert "bounded" in result.content[0].text
    assert result.structured_content["follow_ups"] == [
        {"operation_id": "get_record", "arguments": {"record_id": rest.json()["receipt"]["items"][0]["record_id"]}}
    ]


@pytest.mark.django_db(transaction=True)
def test_shared_proposal_requires_human_review_and_stale_saves_have_distinct_recovery(
    client: Client, admin_client: Client, tmp_path: Path
) -> None:
    first = tmp_path / "example-first"
    second = tmp_path / "example-second"
    for root in (first, second):
        root.mkdir()
        python_project(root)
    agent = PublicMcpClient(ConfiguredApplication())
    context, overflow = asyncio.run(agent.workspace_context(first, {"guidance": ["例" * 5700]}))
    assert overflow.structured_content["data"]["reason"] == "presentation_budget_exceeded"
    record_id = context.json()["guidance"][0]["id"]
    record = client.get(f"/api/records/{record_id}").json()
    owner = client.get("/api/projects/" + context.json()["project_id"]).json()
    registration_data = registration(
        discover(client, second), {"scaffolding_id": owner["scaffolding_id"], "record_id": record_id}
    )
    registered = client.post("/api/projects", registration_data, content_type="application/json")
    assert registered.status_code == 201
    draft = {
        "record_id": record_id,
        "expected_revision": record["revision"],
        "title": "Example revised",
        "category_id": record["category"]["id"],
        "tag_ids": [item["id"] for item in record["tags"]],
        "resources": [],
        "content": record["content"],
    }

    async def propose() -> dict:
        async with PublicMcpClient(ConfiguredApplication()).session() as (session, http):
            await session.initialize()
            preview = await session.call_tool("preview_record_update", draft)
            assert_bounded(preview)
            data = preview.structured_content["data"]
            assert data["reason"] == "shared_authority_approval_required"
            assert data["browser"] in preview.content[0].text
            review = await http.get(data["browser"].removeprefix("#"), headers={"Accept": "application/vnd.siren+json"})
            assert review.status_code == 200
            scope = review.json()["properties"]
            assert len(scope["impact"]["projects"]) == 2
            decision = await session.call_tool(
                "approve_guidance_review",
                {"approval_request_id": data["receipt"], "scope_digest": scope["scope_digest"]},
            )
            assert decision.is_error
            payload = {**draft, "receipt": data["receipt"]}
            denied = await session.call_tool("update_record", payload)
            assert denied.is_error
            assert denied.structured_content["data"]["reason"] == "shared_authority_approval_required"
            return payload

    payload = asyncio.run(propose())
    assert client.get(f"/api/records/{record_id}").json() == record
    approve_guidance(admin_client, payload["receipt"])

    async def commit() -> None:
        async with PublicMcpClient(ConfiguredApplication()).session() as (session, _):
            await session.initialize()
            saved = await session.call_tool("update_record", payload)
            assert not saved.is_error
            stale = await session.call_tool("update_record", payload)
            assert stale.is_error
            assert_bounded(stale)
            assert stale.structured_content["data"]["reason"] == "record_revision_stale"
            assert "Compare" in stale.content[0].text

    asyncio.run(commit())
    latest = client.get(f"/api/records/{record_id}").json()
    assert latest["revision"] == record["revision"] + 1
    assert latest["content"] == record["content"]
