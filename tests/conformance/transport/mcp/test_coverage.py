import asyncio
import json
from pathlib import Path

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ...artifacts_fixture import CompactEvidence
from ...coverage_fixture import CoverageFixture
from ...fixtures import DependencyNames, Documents, Factory, Language, RemoteApi

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_multi_root_health_pages_stay_readable_and_revision_pinned(public_server: str, tmp_path: Path) -> None:
    with httpx2.Client(base_url=public_server, timeout=60) as client:
        factory = Factory(
            RemoteApi(client),
            Documents(),
            DependencyNames("Inventory guidance", "inventory", "Inventory record", "Inventory package"),
        )
        project = factory.project(tmp_path)
        fixture = CoverageFixture(project, factory)
        project.inventory["coverage"] = "closed"
        project.inventory["excluded_directories"] = [{"name": "build", "reason": "Compiler output."}]
        paths = []
        for number in range(8):
            root = f"src/package{number}"
            fixture.add_root(f"package{number}", root, Language.PYTHON)
            paths.append(fixture.extra(root))
        project_id = project.resolution["project"]["id"]
        workspace = {"project_id": project_id, "workspace_id": project.resolution["workspace"]["id"]}

        async def exercise() -> None:
            async with (
                httpx2.AsyncClient(timeout=60) as http,
                streamable_http_client(public_server + "/mcp", http_client=http) as (read, write),
                ClientSession(read, write) as session,
            ):
                await session.initialize()
                body = {"project_id": project_id, **project.publication_body([project.unit])}
                retired = await session.call_tool(
                    "publish_project_architecture_contract", {"project_id": project_id, "units": [project.unit]}
                )
                assert retired.is_error
                conflict = {**project.inventory, "roots": [*project.inventory["roots"], project.inventory["roots"][0]]}
                rejected = await session.call_tool(
                    "publish_project_architecture_contract", {**body, "inventory": conflict}
                )
                assert rejected.is_error
                assert "unique" in rejected.content[0].text
                accepted = await session.call_tool("publish_project_architecture_contract", body)
                assert not accepted.is_error, accepted
                published = accepted.structured_content["data"]
                assert published["version"] == 1
                project.accept(published)
                report = project.report()
                check = await session.call_tool("check_project_health", workspace)
                assert check.is_error
                assert len(json.dumps(check.structured_content).encode()) <= 8192
                summary = check.structured_content["data"]
                assert summary["revision"] == report["revision"]
                assert summary["conformance_failed_count"] == 16
                assert summary["conformance_unverified_count"] == 0
                assert summary["inventory_counts"] == report["comparison"]["scope"]["inventory_counts"]
                assert summary["inventory_coverage"] == "closed"
                assert summary["inventory_roots"] == project.inventory["roots"]
                assert summary["excluded_directories"] == project.inventory["excluded_directories"]
                arguments = {**workspace, "expected_revision": summary["revision"], "limit": 1}
                for collection in ("findings", "receipts"):
                    rows = report["comparison"][collection]
                    offset = next(
                        i
                        for i, row in enumerate(rows)
                        if row["assertion_reference"] == {"kind": "coverage", "unit_key": "package0"}
                    )
                    result = await session.call_tool(
                        f"read_architecture_health_{collection}", {**arguments, "offset": offset}
                    )
                    assert result.structured_content["status"] == "ok", result
                    assert len(json.dumps(result.structured_content).encode()) <= 8192
                    page = result.structured_content["data"]
                    assert page["total"] == len(rows)
                    assert page["revision"] == summary["revision"]
                    (item,) = page["items"]
                    CompactEvidence().check_item(item, rows[offset])
                for path in paths:
                    path.unlink()
                stale = await session.call_tool("read_architecture_health_findings", arguments)
                assert stale.is_error
                recovered = await session.call_tool("check_project_health", workspace)
                assert not recovered.is_error, recovered
                current = recovered.structured_content["data"]
                assert current["revision"] != summary["revision"]
                assert current["conformance_failed_count"] == current["conformance_unverified_count"] == 0
                assert current["inventory_counts"]["observed_files"] == 1

        asyncio.run(exercise())
