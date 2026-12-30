from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from django.test import Client

from ...guidance_reviews import previewed

SIREN_MEDIA_TYPE = "application/vnd.siren+json"


@pytest.fixture
def client() -> Client:
    return Client(HTTP_ACCEPT=SIREN_MEDIA_TYPE)


@pytest.fixture
def registered_project(tmp_path: Path) -> tuple[str, str, Path, str]:
    setup = Client()
    (tmp_path / "uv.lock").write_text("", encoding="utf-8")
    (tmp_path / "app.py").write_text("", encoding="utf-8")
    category = setup.post(
        "/api/records/categories",
        data={"title": "Project", "content_schema": {"type": "object"}},
        content_type="application/json",
    ).json()
    tag = setup.post(
        "/api/records/tags",
        data={"name": "project"},
        content_type="application/json",
    ).json()
    record = setup.post(
        "/api/records",
        data={
            "title": "Project",
            "content": {},
            "category_id": category["id"],
            "tag_ids": [tag["id"]],
            "resources": [],
        },
        content_type="application/json",
    ).json()
    scaffolding = setup.post(
        "/api/scaffoldings",
        data={
            "language_id": "python",
            "name": "Package",
            "description": "Creates a package.",
            "spec": {
                "language": "python",
                "variables": [],
                "templates": [
                    {
                        "path": "__init__.py",
                        "content": "generated\n",
                        "write_mode": "create_if_missing",
                    }
                ],
            },
        },
        content_type="application/json",
    ).json()
    discovery = setup.post(
        "/api/projects/discoveries",
        data={"root": str(tmp_path)},
        content_type="application/json",
    ).json()
    resolution = setup.post(
        "/api/projects",
        data={
            "discovery": discovery,
            "architecture_root": str(tmp_path),
            "boundaries_yaml": "boundaries: {}\n",
            "shape_yaml": "shape:\n  realms:\n    - name: project\n      match: '*'\n",
            "scaffolding_id": scaffolding["id"],
            "record_ids": [],
        },
        content_type="application/json",
    ).json()
    return resolution["project"]["id"], resolution["workspace"]["id"], tmp_path, record["id"]


@pytest.mark.django_db
def test_siren_generates_project_source(
    client: Client,
    registered_project: tuple[str, str, Path, str],
) -> None:
    project_id, workspace_id, root, _ = registered_project
    details = client.get(f"/siren/projects/{project_id}")
    workspace_details = client.get(f"/siren/projects/{project_id}/workspaces/{workspace_id}")

    assert details.status_code == 200
    configurations_link = next(
        link
        for link in details.json()["links"]
        if link["href"] == f"http://testserver/siren/projects/{project_id}/architecture-configurations"
    )
    assert configurations_link["rel"] == ["collection"]
    configurations = client.get(configurations_link["href"].removeprefix("http://testserver"))
    assert configurations.status_code == 200
    configuration_link = configurations.json()["entities"][0]["links"][0]
    configuration = client.get(configuration_link["href"].removeprefix("http://testserver"))
    assert configuration.status_code == 200
    assert configuration.json()["properties"] == {
        "id": configuration_link["href"].split("/")[-1],
        "project_id": project_id,
        "revision": configurations.json()["entities"][0]["properties"]["revision"],
        "boundaries_yaml": "boundaries: {}\n",
        "shape_yaml": "shape:\n  realms:\n    - name: project\n      match: '*'\n",
        "boundaries_document": "boundaries_yaml",
        "shape_document": "shape_yaml",
        "boundaries_total_characters": 15,
        "shape_total_characters": 54,
    }
    action = next(
        action for action in workspace_details.json()["actions"] if action["name"] == "generate_project_source"
    )
    assert action["href"] == (
        f"http://testserver/siren/projects/{project_id}/workspaces/{workspace_id}/source-generations"
    )
    assert action["method"] == "POST"
    assert [field["name"] for field in action["fields"]] == ["destination"]
    structured_form = action["https://modwire.dev/siren/structured-form/v1"]
    assert [control["name"] for control in structured_form["controls"]] == ["parameters"]

    generated = client.post(
        action["href"].removeprefix("http://testserver"),
        data={"destination": "generated", "parameters": {}},
        content_type="application/json",
    )

    assert generated.status_code == 200
    assert generated["Content-Type"] == SIREN_MEDIA_TYPE
    assert generated.json()["class"] == ["command-result"]
    assert generated.json()["properties"] == {"files": ["generated/__init__.py"]}
    assert (root / "generated" / "__init__.py").read_text(encoding="utf-8") == "generated\n"


@pytest.mark.django_db
def test_siren_exposes_operating_contract_lifecycle(
    admin_client: Client,
    client: Client,
    registered_project: tuple[str, str, Path, str],
) -> None:
    project_id, _, project_root, record_id = registered_project
    root = client.get("/siren/").json()
    create_action = next(action for action in root["actions"] if action["name"] == "create_operating_contract")
    context_action = next(action for action in root["actions"] if action["name"] == "get_workspace_context")
    assert create_action["method"] == "POST"
    assert [field["name"] for field in create_action["fields"]] == ["title", "authority", "provenance"]
    assert context_action["method"] == "POST"
    assert [field["name"] for field in context_action["fields"]] == ["root", "task"]

    created = client.post(
        urlsplit(create_action["href"]).path,
        data={
            "title": "Example Siren operating contract",
            "authority": "example:siren:operating-contract",
            "provenance": "example-siren-test",
        },
        content_type="application/json",
    )
    assert created.status_code == 201
    contract = created.json()["properties"]
    created_actions = {action["name"]: action for action in created.json()["actions"]}
    assert "get_operating_contract" in created_actions

    published = client.post(
        f"/siren/projects/operating-contracts/{contract['id']}/revisions",
        data=previewed(
            client,
            urlsplit(created_actions["preview_operating_contract_revision"]["href"]).path,
            {"record_ids": [record_id], "references": []},
        ),
        content_type="application/json",
    )
    assert published.status_code == 201
    assert published.json()["properties"]["contract_id"] == contract["id"]
    assert published.json()["properties"]["version"] == 1

    retrieved = client.get(urlsplit(created_actions["get_operating_contract"]["href"]).path)
    assert retrieved.status_code == 200
    assert retrieved.json()["properties"] == contract

    project = client.get(f"/siren/projects/{project_id}").json()
    project_actions = {action["name"]: action for action in project["actions"]}
    assert {
        "bind_project_operating_contract",
        "get_project_operating_contract_binding",
        "replace_project_operating_contract_binding",
    } <= project_actions.keys()

    unconfigured = client.get(urlsplit(project_actions["get_project_operating_contract_binding"]["href"]).path)
    assert unconfigured.status_code == 409

    binding = {
        "contract_id": contract["id"],
        "version": 1,
        "update_policy": "pinned",
    }
    preview_url = urlsplit(project_actions["preview_operating_contract_binding"]["href"]).path
    bound = client.post(
        urlsplit(project_actions["bind_project_operating_contract"]["href"]).path,
        data=previewed(client, preview_url, binding),
        content_type="application/json",
    )
    assert bound.status_code == 201
    assert bound.json()["properties"]["state"] == "configured"
    assert bound.json()["properties"]["effective_revision"]["version"] == 1

    replaced = client.put(
        urlsplit(project_actions["replace_project_operating_contract_binding"]["href"]).path,
        data=previewed(client, preview_url, {**binding, "update_policy": "follow-latest"}, admin_client),
        content_type="application/json",
    )
    assert replaced.status_code == 200
    assert replaced.json()["properties"]["update_policy"] == "follow-latest"

    fetched = client.get(urlsplit(project_actions["get_project_operating_contract_binding"]["href"]).path)
    assert fetched.status_code == 200
    assert fetched.json()["properties"] == replaced.json()["properties"]

    context = client.post(
        urlsplit(context_action["href"]).path,
        data={"root": str(project_root), "task": "Apply project guidance"},
        content_type="application/json",
    )
    assert context.status_code == 200
    assert context["Content-Type"] == SIREN_MEDIA_TYPE
    assert context.json()["properties"]["receipt"]["items"][0]["record_id"] == record_id
    assert context.json()["properties"]["receipt"]["stop_condition"] == "selected-guidance-and-checks"


@pytest.mark.django_db
def test_siren_rejects_unknown_nested_contract_revision_input_without_consuming_a_version(
    client: Client,
    registered_project: tuple[str, str, Path, str],
) -> None:
    _, _, _, record_id = registered_project
    created = client.post(
        "/siren/projects/operating-contracts",
        data={
            "title": "Strict Siren operating contract",
            "authority": "example:siren:strict-operating-contract",
            "provenance": "siren-verification",
        },
        content_type="application/json",
    )
    assert created.status_code == 201
    contract_id = created.json()["properties"]["id"]
    url = f"/siren/projects/operating-contracts/{contract_id}/revisions"
    payload = {
        "record_ids": [record_id],
        "references": [
            {
                "kind": "policy",
                "id": "strict-siren-policy",
                "authority": "example:siren:policy",
                "revision": "1",
                "unexpected": True,
            }
        ],
    }

    rejected = client.post(url, data=payload, content_type="application/json")

    assert rejected.status_code == 422
    assert rejected["Content-Type"] == SIREN_MEDIA_TYPE
    assert rejected.json()["class"] == ["error"]
    assert rejected.json()["properties"]["detail"][0]["type"] == "extra_forbidden"

    del payload["references"][0]["unexpected"]
    recovered = client.post(
        url,
        data=previewed(client, url.removesuffix("revisions") + "revision-preview", payload),
        content_type="application/json",
    )

    assert recovered.status_code == 201
    assert recovered.json()["properties"]["version"] == 1


@pytest.mark.django_db
def test_siren_exposes_guidance_relationship_identity(
    client: Client,
    registered_project: tuple[str, str, Path, str],
) -> None:
    project_id, _, _, record_id = registered_project
    project = client.get(f"/siren/projects/{project_id}").json()
    relationships_link = next(
        link
        for link in project["links"]
        if link["href"] == f"http://testserver/siren/projects/{project_id}/guidance-relationships"
    )
    relationships = client.get(urlsplit(relationships_link["href"]).path)
    actions = {action["name"]: action for action in relationships.json()["actions"]}
    replace_action = actions["replace_guidance_relationships"]

    assert relationships_link["rel"] == ["collection"]
    assert relationships.status_code == 200
    assert replace_action["method"] == "PUT"
    assert [
        control["name"] for control in replace_action["https://modwire.dev/siren/structured-form/v1"]["controls"]
    ] == ["relationships"]

    replaced = client.put(
        urlsplit(replace_action["href"]).path,
        data={
            "relationships": [
                {
                    "source_record_id": record_id,
                    "target_record_id": record_id,
                    "kind": "containment",
                }
            ]
        },
        content_type="application/json",
    )
    found = client.get(urlsplit(relationships_link["href"]).path)

    assert replaced.status_code == 200
    assert found.status_code == 200
    properties = found.json()["entities"][0]["properties"]
    assert properties == {
        "id": properties["id"],
        "project_id": project_id,
        "source_record_id": record_id,
        "target_record_id": record_id,
        "kind": "containment",
    }


@pytest.mark.django_db
def test_siren_projects_bounded_project_collection_pages(
    client: Client,
    registered_project: tuple[str, str, Path, str],
) -> None:
    project_id, _, root, record_id = registered_project
    setup = Client()
    project = setup.get(f"/api/projects/{project_id}").json()
    second_root = root / "second-project"
    second_root.mkdir()
    (second_root / "uv.lock").write_text("", encoding="utf-8")
    (second_root / "app.py").write_text("", encoding="utf-8")
    discovery = setup.post(
        "/api/projects/discoveries",
        data={"root": str(second_root)},
        content_type="application/json",
    )
    assert discovery.status_code == 200
    second_project = setup.post(
        "/api/projects",
        data={
            "discovery": discovery.json(),
            "architecture_root": str(second_root),
            "boundaries_yaml": "boundaries: {}\n",
            "shape_yaml": "shape:\n  realms:\n    - name: project\n      match: '*'\n",
            "scaffolding_id": project["scaffolding_id"],
            "record_ids": [],
        },
        content_type="application/json",
    )
    assert second_project.status_code == 201
    for index in range(1):
        workspace_root = root / f"worktree-{index}"
        workspace_root.mkdir()
        bound = setup.post(
            f"/api/projects/{project_id}/workspaces",
            data={"root": str(workspace_root), "architecture_root": str(workspace_root)},
            content_type="application/json",
        )
        assert bound.status_code == 201
    record = setup.get(f"/api/records/{record_id}").json()
    records = [record_id]
    for index in range(2):
        created = setup.post(
            "/api/records",
            data={
                "title": f"Siren page guidance {index}",
                "content": {},
                "category_id": record["category"]["id"],
                "tag_ids": [tag["id"] for tag in record["tags"]],
                "resources": [],
            },
            content_type="application/json",
        )
        assert created.status_code == 201
        records.append(created.json()["id"])
    scopes = setup.put(
        f"/api/projects/{project_id}/guidance-scopes",
        data={"record_ids": records[:2]},
        content_type="application/json",
    )
    relationships = setup.put(
        f"/api/projects/{project_id}/guidance-relationships",
        data={
            "relationships": [
                {
                    "source_record_id": source,
                    "target_record_id": target,
                    "kind": "containment",
                }
                for source, target in zip(records[:2], records[1:], strict=True)
            ]
        },
        content_type="application/json",
    )
    assert scopes.status_code == 200
    assert relationships.status_code == 200

    paths = (
        "/siren/projects",
        f"/siren/projects/{project_id}/workspaces",
        f"/siren/projects/{project_id}/guidance-scopes",
        f"/siren/projects/{project_id}/guidance-relationships",
    )
    for path in paths:
        first = client.get(path, {"offset": 0, "limit": 1})

        assert first.status_code == 200
        assert first.json()["properties"] == {
            "has_more": True,
            "next_offset": 1,
            "limit": 1,
        }
        assert len(first.json()["entities"]) == 1
        next_link = next(link for link in first.json()["links"] if link["rel"] == ["next"])
        split_next = urlsplit(next_link["href"])
        assert parse_qs(split_next.query) == {"offset": ["1"], "limit": ["1"]}

        final = client.get(f"{split_next.path}?{split_next.query}")
        assert final.status_code == 200
        assert final.json()["properties"] == {
            "has_more": False,
            "next_offset": 2,
            "limit": 1,
        }
        assert len(final.json()["entities"]) == 1
        assert all(link["rel"] != ["next"] for link in final.json()["links"])

    configurations = client.get(
        f"/siren/projects/{project_id}/architecture-configurations",
        {"offset": 0, "limit": 1},
    )
    assert configurations.status_code == 200
    assert configurations.json()["properties"] == {
        "has_more": False,
        "next_offset": 1,
        "limit": 1,
    }
    assert len(configurations.json()["entities"]) == 1
    assert all(link["rel"] != ["next"] for link in configurations.json()["links"])
