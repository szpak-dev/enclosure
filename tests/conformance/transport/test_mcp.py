import asyncio
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ..artifacts_fixture import CompactEvidence
from ..coverage_fixture import CoverageFixture
from ..fixtures import DependencyNames, Document, Documents, Factory, Language, RemoteApi, Source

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
