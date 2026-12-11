from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

import httpx2
from django.test import Client
from mcp import ClientSession
from mcp.types import CallToolResult
from pydantic import JsonValue


@dataclass(frozen=True)
class LargeDiagram:
    def create(self) -> dict[str, JsonValue]:
        client = Client()
        diagram_set = client.post(
            "/api/diagram-sets",
            data={"title": "Large diagrams", "description": "Siren projection boundary."},
            content_type="application/json",
        )
        assert diagram_set.status_code == 201
        diagram = client.post(
            f"/api/diagram-sets/{diagram_set.json()['id']}/diagrams",
            data={"title": "Large flow", "kind": "flowchart"},
            content_type="application/json",
        )
        assert diagram.status_code == 201
        commands = [
            {
                "operation": "add_start" if index == 0 else "add_end" if index == 19 else "add_node",
                "arguments": {"id": f"node-{index}", "label": "x" * 2_000},
            }
            for index in range(20)
        ] + [
            {
                "operation": "add_flow",
                "arguments": {
                    "id": f"flow-{index}",
                    "source_id": f"node-{index}",
                    "target_id": f"node-{index + 1}",
                },
            }
            for index in range(19)
        ]
        applied = client.post(
            f"/api/diagrams/{diagram.json()['id']}/command-batches",
            data={"expected_revision": diagram.json()["revision"], "commands": commands},
            content_type="application/json",
        )
        assert applied.status_code == 200
        assert applied.json()["applied_count"] == len(commands)
        stored = client.get(f"/api/diagrams/{diagram.json()['id']}")
        assert stored.status_code == 200
        assert stored.json()["revision"] == applied.json()["revision"]
        return stored.json()

    async def read(
        self,
        connection: AbstractAsyncContextManager[tuple[ClientSession, httpx2.AsyncClient]],
        diagram: dict[str, JsonValue],
    ) -> tuple[CallToolResult, CallToolResult]:
        async with connection as (session, _):
            await session.initialize()
            summary = await session.call_tool("get_diagram", {"diagram_id": diagram["id"]})
            content = await session.call_tool(
                "read_diagram_content",
                {
                    "diagram_id": diagram["id"],
                    "document": "source",
                    "expected_revision": diagram["revision"],
                    "offset": 1024,
                    "limit": 512,
                },
            )
        return summary, content
