import asyncio
from pathlib import Path

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ...artifacts_fixture import CompactEvidence
from ...fixtures import Conclusion, Document, Documents, Factory, Language, RemoteApi, Source

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_callable_receipts_and_evidence_agree_across_transports(public_server: str, tmp_path: Path) -> None:
    documents = Documents(vocabulary="v2")
    with httpx2.Client(base_url=public_server, timeout=30) as http:
        project = Factory(RemoteApi(http), documents).project(
            tmp_path, Language.TYPESCRIPT, Document.CALLABLE_CLASS, Source.ORDERED
        )
        project.activate()
        report = project.report()
        assert report["comparison"]["conclusion"] == Conclusion.CONFORMS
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
                model = documents.read(Document.MODEL)
                rejected = await session.call_tool("publish_universal_model", {**model, "vocabulary_revision": "v1"})
                assert rejected.is_error
                published = await session.call_tool("publish_universal_model", model)
                assert not published.is_error
                assert published.structured_content["data"]["revision"] == project.authoring.model["revision"]
                for collection in ("receipts", "evidence"):
                    path = project.health_url().removesuffix("health-violations") + f"architecture-health-{collection}"
                    offset = 0
                    while True:
                        page = await session.call_tool(
                            f"read_architecture_health_{collection}", {**identity, "offset": offset, "limit": 1}
                        )
                        assert not page.is_error and page.structured_content["status"] == "ok"
                        data = page.structured_content["data"]
                        response = await transport.get(
                            path, params={"expected_revision": report["revision"], "offset": offset, "limit": 1}
                        )
                        assert response.status_code == 200
                        data.pop("links")
                        CompactEvidence().check_page(collection, data, response.json())
                        assert data["offset"] == offset and data["total"] == 4
                        assert data["next_offset"] == offset + 1
                        if not data["has_more"]:
                            break
                        offset = data["next_offset"]

        asyncio.run(exercise())
