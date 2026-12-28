import asyncio
from http import HTTPStatus
from pathlib import Path

import httpx2
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ...fixtures import Documents, Factory, Language, RemoteApi

pytestmark = [pytest.mark.health, pytest.mark.health_serial, pytest.mark.health_process]


def test_incomplete_units_are_atomic_across_http_and_mcp(public_server: str, tmp_path: Path) -> None:
    with httpx2.Client(base_url=public_server, timeout=60) as client:
        factory = Factory(RemoteApi(client), Documents())
        project = factory.project(tmp_path)
        original = project.publish([project.unit])
        archived = project.manifest(original)
        author = project.authoring
        directory = author.empty("treeView-beta")
        author.apply(directory, [{"operation": "add_directory", "arguments": {"id": "folder", "label": "folder"}}])
        draft = author.empty()
        author.apply(
            draft,
            [{"operation": "add_namespace", "arguments": {"id": "group", "label": "Group"}}],
            HTTPStatus.UNPROCESSABLE_ENTITY,
        )
        assert author.diagram(draft["id"])["revision"] == draft["revision"]
        tree = author.tree("another.py")
        classes = author.classes()
        scope = factory.scope(Language.PYTHON)
        extra = factory.unit(author, tree, classes, scope)
        first = {**project.unit, "authoring": extra["authoring"]}
        combined = {
            **first,
            "diagrams": first["diagrams"] + extra["diagrams"],
            "placements": first["placements"] + extra["placements"],
        }
        files, declarations = extra["diagrams"]
        duplicate = author.tree("another.py")
        conflicting = {**files, "diagram_id": duplicate["id"], "expected_revision": duplicate["revision"]}
        directory_only = factory.unit(author, author.diagram(directory["id"]), classes, scope)
        unfinished = factory.unit(author, tree, draft, scope)
        attacks = (
            ([declarations], [], "at least one TreeView"),
            ([files], [], "requires a ClassDiagram"),
            (directory_only["diagrams"], [], "declared TreeView file"),
            (unfinished["diagrams"], [], draft["id"]),
            ([files, declarations, conflicting], extra["placements"], duplicate["id"]),
            (
                extra["diagrams"],
                [{**extra["placements"][0], "tree_diagram_id": project.tree["id"]}],
                project.tree["id"],
            ),
            (extra["diagrams"], [], classes["id"]),
        )
        project_id = project.resolution["project"]["id"]

        async def exercise() -> None:
            async with (
                httpx2.AsyncClient(timeout=60) as http,
                streamable_http_client(public_server + "/mcp", http_client=http) as (read, write),
                ClientSession(read, write) as session,
            ):
                await session.initialize()
                for diagrams, placements, diagnostic in attacks:
                    invalid = {**extra, "key": "incomplete", "diagrams": diagrams, "placements": placements}
                    body = project.publication_body([first, invalid])
                    error = project.api.post(project.publications_url(), body, HTTPStatus.UNPROCESSABLE_ENTITY)
                    assert invalid["key"] in error["detail"] and diagnostic in error["detail"], error
                    rejected = await session.call_tool(
                        "publish_project_architecture_contract", {"project_id": project_id, **body}
                    )
                    assert rejected.is_error, rejected
                    assert error["detail"] in rejected.content[0].text
                for removed in extra["diagrams"]:
                    remaining = [entry for entry in combined["diagrams"] if entry != removed]
                    incomplete = {**combined, "diagrams": remaining}
                    error = project.api.post(
                        project.publications_url(),
                        project.publication_body([incomplete]),
                        HTTPStatus.UNPROCESSABLE_ENTITY,
                    )
                    assert removed["diagram_id"] in error["detail"]
                assert project.manifest(original) == archived
                recovered = await session.call_tool(
                    "publish_project_architecture_contract",
                    {"project_id": project_id, **project.publication_body([combined])},
                )
                assert not recovered.is_error, recovered
                receipt = recovered.structured_content["data"]
                assert receipt["version"] == original["version"] + 1
                (unit,) = project.manifest(receipt)["units"]
                assert unit["placements"] == combined["placements"]
                assert {d["diagram_id"]: d["diagram_revision"] for d in unit["diagram_revisions"]} == {
                    d["diagram_id"]: d["expected_revision"] for d in combined["diagrams"]
                }
                assert {item["path"] for item in unit["assertions"] if item["kind"] == "file"} == {
                    "src/example/service.py",
                    "src/example/another.py",
                }
                expected = {project.classes["id"], classes["id"]}
                assert {item["diagram_id"] for item in unit["assertions"] if item["kind"] == "class"} == expected
                for kind in ("property", "method"):
                    assert {
                        item["owner"]["diagram_id"] for item in unit["assertions"] if item["kind"] == kind
                    } == expected

        asyncio.run(exercise())
