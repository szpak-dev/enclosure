import json
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

import httpx2
from asgiref.sync import sync_to_async

from tests.guidance_reviews import approve_guidance, example_reviewer


async def accept_architecture(client: httpx2.AsyncClient, root: Path, project_id: str) -> None:
    fixtures = Path(__file__).parents[2] / "fixtures"
    data = fixtures / "conformance"
    source = root / "src/example"
    source.mkdir(parents=True)
    copyfile(fixtures / "source/conformance/python/baseline/service.py", source / "service.py")
    published_model = await client.post(
        "/api/diagrams/universal-models", json=json.loads((data / "model.json").read_text())
    )
    published_model.raise_for_status()
    model = published_model.json()
    group = await client.post(
        "/api/diagram-sets", json={"title": "Example architecture", "description": "Example accepted health contract."}
    )
    group.raise_for_status()
    group_id = group.json()["id"]
    created_tree = await client.post(
        f"/api/diagram-sets/{group_id}/diagram-batches",
        json={
            "title": "Example files",
            "kind": "treeView-beta",
            "commands": [{"operation": "add_file", "arguments": {"id": "example-file", "label": "service.py"}}],
        },
    )
    created_tree.raise_for_status()
    tree_response = await client.get(f"/api/diagrams/{created_tree.json()['diagram_id']}")
    tree_response.raise_for_status()
    tree = tree_response.json()
    created_class = await client.post(
        f"/api/diagram-sets/{group_id}/diagrams", json={"title": "Example class", "kind": "classDiagram"}
    )
    created_class.raise_for_status()
    classes = created_class.json()
    context_response = await client.post(
        f"/api/diagram-sets/{group_id}/authoring-model",
        json={
            "model_revision": model["revision"],
            "bindings": [
                {
                    "diagram_id": classes["id"],
                    "class_element_id": "example-service",
                    "identity": {"namespace": "example", "key": "ExampleService"},
                }
            ],
        },
    )
    context_response.raise_for_status()
    applied = await client.post(
        f"/api/diagrams/{classes['id']}/command-batches",
        json={
            "expected_revision": classes["revision"],
            "commands": json.loads((data / "class.json").read_text())["commands"],
        },
    )
    applied.raise_for_status()
    class_response = await client.get(f"/api/diagrams/{classes['id']}")
    class_response.raise_for_status()
    classes = class_response.json()
    profiles = json.loads((data / "profiles.json").read_text())
    scope = {
        "key": "python",
        "root": "src/example",
        "profile": next(item for item in profiles if item["profile_id"] == "python"),
        "language": "python",
        "language_version": {"kind": "UnknownSourceVersion"},
        "dialect": {"kind": "UnknownSourceVersion"},
        "scan_policy": {"excluded_patterns": [], "follow_symlinks": False},
    }
    configuration_content = {
        "model_revision": model["revision"],
        "vocabulary_revision": "v1",
        "scopes": [json.dumps(scope, ensure_ascii=False, separators=(",", ":"))],
        "nominal_bindings": [],
    }
    digest = sha256(
        json.dumps(configuration_content, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()
    publication = await client.post(
        f"/api/projects/{project_id}/architecture-contract-publications",
        json={
            "inventory": json.loads((data / "inventory.json").read_text()),
            "units": [
                {
                    "key": "example",
                    "diagram_set_id": group_id,
                    "source_root": "src/example",
                    "diagrams": [
                        {"diagram_id": tree["id"], "expected_revision": tree["revision"], "kind": "treeView-beta"},
                        {"diagram_id": classes["id"], "expected_revision": classes["revision"], "kind": "classDiagram"},
                    ],
                    "placements": [
                        {
                            "class_diagram_id": classes["id"],
                            "class_element_id": "example-service",
                            "tree_diagram_id": tree["id"],
                            "file_element_id": "example-file",
                            "scope_key": "python",
                            "source_owner": [],
                        }
                    ],
                    "authoring": context_response.json(),
                    "correspondence": {**configuration_content, "scopes": [scope], "digest": digest},
                    "omitted_facets": [],
                }
            ],
        },
    )
    publication.raise_for_status()
    document = publication.json()
    binding = await client.get(f"/api/projects/{project_id}/operating-contract-binding")
    binding.raise_for_status()
    value = binding.json()
    contract = f"/api/projects/operating-contracts/{value['contract']['id']}"
    payload = {
        "record_ids": [item["id"] for item in value["effective_revision"]["references"] if item["kind"] == "guidance"],
        "references": [
            {
                "kind": "architecture",
                "id": document["id"],
                "authority": document["authority"],
                "revision": document["revision"],
            }
        ],
    }
    reviewer = await sync_to_async(example_reviewer)()
    preview = await client.post(contract + "/revision-preview", json=payload)
    preview.raise_for_status()
    receipt = preview.json()["receipt"]
    await sync_to_async(approve_guidance)(reviewer, receipt)
    accepted = await client.post(contract + "/revisions", json={**payload, "receipt": receipt})
    accepted.raise_for_status()
