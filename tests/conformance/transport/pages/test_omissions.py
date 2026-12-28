import asyncio
from http import HTTPStatus
from pathlib import Path

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ...artifacts_fixture import ArtifactPages, Collection
from ...fixtures import Documents, Factory, Project, RemoteApi, Source
from ...omissions_fixture import OmissionsFixture


@pytest.mark.django_db
@pytest.mark.health
def test_omission_pages_preserve_reasons_and_view_identity(project: Project) -> None:
    unit = OmissionsFixture(project).unit("Example accepted unconstrained type: żółć.")
    project.accept(project.publish([unit]))
    project.source(Source.PROPERTY_INTEGER)
    report = project.report()
    expected = report["comparison"]["scope"]["omitted_assertions"]
    assert len(expected) == 8
    pages = ArtifactPages(project, report["revision"])
    for offset, limit in ((-1, 1), (0, 0), (0, 201), (9, 1)):
        project.api.get(pages.url(Collection.OMISSIONS, offset, limit), HTTPStatus.UNPROCESSABLE_ENTITY)
    recovered = []
    for offset in range(0, 8, 3):
        page = project.api.get(pages.url(Collection.OMISSIONS, offset, 3))
        assert page["revision"] == report["revision"]
        assert page["total"] == 8
        assert page["offset"] == offset
        assert page["next_offset"] == min(offset + 3, 8)
        assert page["has_more"] == (offset + 3 < 8)
        recovered.extend(page["items"])
    assert recovered == expected
    assert all(item["omission"] in unit["omitted_facets"] for item in recovered)
    assert {item["assertion_reference"]["owner"]["diagram_id"] for item in recovered} == {
        item["coordinate"]["diagram_id"] for item in unit["omitted_facets"]
    }
    assert all(item["omission"]["reason"] == "Example accepted unconstrained type: żółć." for item in recovered)
    final = project.api.get(pages.url(Collection.OMISSIONS, 8, 3))
    assert final["items"] == []
    assert final["next_offset"] == 8
    assert final["has_more"] is False
    project.source(Source.BASELINE)
    project.api.get(pages.url(Collection.OMISSIONS), HTTPStatus.UNPROCESSABLE_ENTITY)
    current = project.report()
    assert current["revision"] != report["revision"]
    assert (
        project.api.get(ArtifactPages(project, current["revision"]).url(Collection.OMISSIONS, limit=200))["items"]
        == expected
    )


@pytest.mark.health
@pytest.mark.health_serial
@pytest.mark.health_process
def test_mcp_omission_counts_reasons_and_bounded_recovery(public_server: str, tmp_path: Path) -> None:
    with httpx2.Client(base_url=public_server, timeout=30) as client:
        project = Factory(RemoteApi(client), Documents()).project(tmp_path)
        unit = OmissionsFixture(project).unit("Example accepted reason żółć. " * 40)
        project.accept(project.publish([unit]))
        report = project.report()
        expected = report["comparison"]["scope"]["omitted_assertions"]
        identity = {
            "project_id": project.resolution["project"]["id"],
            "workspace_id": project.resolution["workspace"]["id"],
        }

        async def exercise() -> None:
            async with (
                httpx2.AsyncClient(timeout=30, base_url=public_server) as http,
                streamable_http_client(public_server + "/mcp", http_client=http) as (read, write),
                ClientSession(read, write) as session,
            ):
                await session.initialize()
                summary = await session.call_tool("check_project_health", identity)
                assert not summary.is_error, summary
                data = summary.structured_content["data"]
                assert data["omitted_assertion_count"] == 8
                assert data["excluded_characteristics"] == report["comparison"]["scope"]["excluded_characteristics"]
                assert any(
                    item["operation_id"] == "read_architecture_health_omissions"
                    for item in summary.structured_content["follow_ups"]
                )
                operation = "read_architecture_health_omissions"
                pin = {**identity, "expected_revision": report["revision"]}
                for bounds in ({"offset": -1, "limit": 1}, {"offset": 0, "limit": 201}):
                    rejected = await session.call_tool(operation, {**pin, **bounds})
                    assert rejected.is_error
                offset, limit, retries = 0, 8, 0
                recovered = []
                while True:
                    result = await session.call_tool(operation, {**pin, "offset": offset, "limit": limit})
                    assert not result.is_error, result
                    page = result.structured_content["data"]
                    if result.structured_content["status"] == "incomplete":
                        assert page["reason"] == "presentation_budget_exceeded"
                        assert page["offset"] == offset
                        assert 0 < page["retry_limit"] < limit
                        limit = page["retry_limit"]
                        retries += 1
                        continue
                    response = await http.get(
                        ArtifactPages(project, report["revision"]).url(Collection.OMISSIONS, offset, limit)
                    )
                    assert response.status_code == HTTPStatus.OK
                    assert page.pop("links")
                    assert page == response.json()
                    assert page["total"] == 8
                    recovered.extend(page["items"])
                    offset = page["next_offset"]
                    if not page["has_more"]:
                        break
                assert retries > 0
                assert recovered == expected
                project.source(Source.PROPERTY_INTEGER)
                stale = await session.call_tool(operation, {**pin, "offset": 0, "limit": 1})
                assert stale.is_error
                current = await session.call_tool("check_project_health", identity)
                assert not current.is_error, current
                restored = await session.call_tool(
                    operation,
                    {
                        **pin,
                        "expected_revision": current.structured_content["data"]["revision"],
                        "offset": 0,
                        "limit": 1,
                    },
                )
                assert not restored.is_error, restored
                assert restored.structured_content["data"]["items"] == expected[:1]
                project.source(Source.BASELINE)
                project.accept(project.publish([{**project.unit, "authoring": project.authoring.context()}]))
                complete = await session.call_tool("check_project_health", identity)
                assert not complete.is_error, complete
                assert complete.structured_content["data"]["omitted_assertion_count"] == 0
                assert (
                    complete.structured_content["data"]["excluded_characteristics"] == data["excluded_characteristics"]
                )
                empty = await session.call_tool(
                    operation,
                    {
                        **pin,
                        "expected_revision": complete.structured_content["data"]["revision"],
                        "offset": 0,
                        "limit": 1,
                    },
                )
                assert not empty.is_error, empty
                assert empty.structured_content["data"]["total"] == 0
                assert empty.structured_content["data"]["items"] == []
                assert empty.structured_content["data"]["has_more"] is False

        asyncio.run(exercise())
