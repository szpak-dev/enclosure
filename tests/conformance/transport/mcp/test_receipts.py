import asyncio
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ...artifacts_fixture import CompactEvidence
from ...fixtures import Document, Documents, Factory, RemoteApi, Source

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_mcp_receipts_and_evidence_match_http(public_server: str, tmp_path: Path) -> None:
    with httpx2.Client(base_url=public_server, timeout=30) as http:
        project = Factory(RemoteApi(http), Documents()).project(
            tmp_path, document=Document.METHODS_CLASS, source=Source.METHOD_PARAMETER
        )
        project.activate()
        report = project.report()
        identity = {
            "project_id": project.resolution["project"]["id"],
            "workspace_id": project.resolution["workspace"]["id"],
            "expected_revision": report["revision"],
        }

        async def exercise() -> None:
            async with (
                httpx2.AsyncClient(timeout=30, base_url=public_server) as transport,
                streamable_http_client(public_server + "/mcp", http_client=transport) as (read, write),
                ClientSession(read, write) as session,
            ):
                await session.initialize()
                limits = {}
                for collection in ("receipts", "evidence"):
                    operation = f"read_architecture_health_{collection}"
                    path = project.health_url().removesuffix("health-violations") + f"architecture-health-{collection}"
                    offset = 0
                    limit = 12
                    retries = 0
                    items = []
                    while True:
                        arguments = {**identity, "offset": offset, "limit": limit}
                        result = await session.call_tool(operation, arguments)
                        assert not result.is_error, result
                        page = result.structured_content["data"]
                        if result.structured_content["status"] == "incomplete":
                            retries += 1
                            assert page == {
                                "reason": "presentation_budget_exceeded",
                                "offset": offset,
                                "requested_limit": limit,
                                "retry_limit": limit // 2,
                            }
                            assert 0 < page["retry_limit"] < limit
                            limit = page["retry_limit"]
                            assert result.structured_content["follow_ups"] == [
                                {"operation_id": operation, "arguments": {**arguments, "limit": limit}}
                            ]
                            continue
                        response = await transport.get(
                            path, params={"expected_revision": report["revision"], "offset": offset, "limit": limit}
                        )
                        assert response.status_code == 200
                        links = page.pop("links")
                        CompactEvidence().check_page(collection, page, response.json())
                        for relation, linked_offset in (("self", offset), ("next", page["next_offset"])):
                            matching = [link for link in links if relation in link["rel"]]
                            if relation == "next" and not page["has_more"]:
                                assert not matching
                                continue
                            assert len(matching) == 1
                            target = urlsplit(matching[0]["href"])
                            assert target.path == path.replace("/api/", "/siren/", 1)
                            assert parse_qs(target.query) == {
                                "expected_revision": [report["revision"]],
                                "offset": [str(linked_offset)],
                                "limit": [str(limit)],
                            }
                        assert page["offset"] == offset
                        assert page["revision"] == report["revision"]
                        assert page["total"] > limit
                        assert len(page["items"]) <= limit
                        items.extend(page["items"])
                        assert page["next_offset"] == offset + len(page["items"])
                        offset = page["next_offset"]
                        if not page["has_more"]:
                            break
                        assert page["items"]
                    assert len(items) == page["total"]
                    assert retries > 0
                    limits[collection] = limit
                    assert len({json.dumps(item, sort_keys=True) for item in items}) == len(items)
                    if collection == "receipts":
                        for receipt, original in zip(items, report["comparison"]["receipts"], strict=True):
                            CompactEvidence().check_item(receipt, original)
                    for bounds in ({"offset": -1, "limit": 200}, {"offset": 0, "limit": 201}):
                        rejected = await session.call_tool(operation, {**identity, **bounds})
                        assert rejected.is_error
                project.source(Source.METHODS)
                current = project.report()
                for collection in ("receipts", "evidence"):
                    operation = f"read_architecture_health_{collection}"
                    limit = limits[collection]
                    stale = await session.call_tool(operation, {**identity, "offset": 0, "limit": 200})
                    assert stale.is_error
                    recovered = await session.call_tool(
                        operation, {**identity, "expected_revision": current["revision"], "offset": 0, "limit": limit}
                    )
                    assert not recovered.is_error, recovered
                    response = await transport.get(
                        project.health_url().removesuffix("health-violations") + f"architecture-health-{collection}",
                        params={"expected_revision": current["revision"], "offset": 0, "limit": limit},
                    )
                    assert response.status_code == 200
                    recovered_page = recovered.structured_content["data"]
                    assert recovered_page.pop("links")
                    CompactEvidence().check_page(collection, recovered_page, response.json())

        asyncio.run(exercise())
