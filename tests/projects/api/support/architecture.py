import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

from django.test import Client

from tests.guidance_reviews import example_reviewer, previewed


@dataclass(frozen=True)
class ArchitectureContractFixture:
    client: Client
    project_id: str
    diagram_set_id: str

    def create_diagram_batch(
        self,
        title: str,
        kind: str,
        commands: list[dict[str, object]],
    ) -> dict[str, object]:
        if kind == "classDiagram":
            model = json.loads((Path(__file__).parents[3] / "fixtures/conformance/model.json").read_text())
            published = self.client.post("/api/diagrams/universal-models", data=model, content_type="application/json")
            assert published.status_code == 201, published.json()
            created = self.client.post(
                f"/api/diagram-sets/{self.diagram_set_id}/diagrams",
                data={"title": title, "kind": kind},
                content_type="application/json",
            )
            assert created.status_code == 201, created.json()
            diagram = created.json()
            initialized = self.client.post(
                f"/api/diagram-sets/{self.diagram_set_id}/authoring-model",
                data={
                    "model_revision": published.json()["revision"],
                    "bindings": [
                        {
                            "diagram_id": diagram["id"],
                            "class_element_id": command["arguments"]["id"],
                            "identity": {"namespace": "example", "key": command["arguments"]["label"]},
                        }
                        for command in commands
                    ],
                },
                content_type="application/json",
            )
            assert initialized.status_code == 201, initialized.json()
            applied = self.client.post(
                f"/api/diagrams/{diagram['id']}/command-batches",
                data={"expected_revision": diagram["revision"], "commands": commands},
                content_type="application/json",
            )
            assert applied.status_code == 200, applied.json()
            return self.client.get(f"/api/diagrams/{diagram['id']}").json()
        created = self.client.post(
            f"/api/diagram-sets/{self.diagram_set_id}/diagram-batches",
            data={"title": title, "kind": kind, "commands": commands},
            content_type="application/json",
        )
        assert created.status_code == 201, created.json()
        return self.client.get(f"/api/diagrams/{created.json()['diagram_id']}").json()

    def publication_body(
        self,
        tree: dict[str, object],
        uml: dict[str, object],
        coverage: str = "closed",
    ) -> dict[str, object]:
        context = self.client.get(f"/api/diagram-sets/{self.diagram_set_id}/authoring-model").json()
        profiles = json.loads((Path(__file__).parents[3] / "fixtures/conformance/profiles.json").read_text())
        scope = {
            "key": "python",
            "root": "src/example",
            "profile": next(item for item in profiles if item["profile_id"] == "python"),
            "language": "python",
            "language_version": {"kind": "UnknownSourceVersion"},
            "dialect": {"kind": "UnknownSourceVersion"},
            "scan_policy": {"excluded_patterns": [], "follow_symlinks": False},
        }
        content = {
            "model_revision": context["model"]["revision"],
            "vocabulary_revision": "v1",
            "scopes": [json.dumps(scope, ensure_ascii=False, separators=(",", ":"))],
            "nominal_bindings": [],
        }
        digest = sha256(
            json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest()
        configuration = {**content, "scopes": [scope], "digest": digest}
        inventory = json.loads((Path(__file__).parents[3] / "fixtures/conformance/inventory.json").read_text())
        inventory["coverage"] = coverage
        inventory["exclusions"] = [{"path": "src/example/generated", "reason": "Generated source."}]
        return {
            "inventory": inventory,
            "units": [
                {
                    "key": "application",
                    "diagram_set_id": self.diagram_set_id,
                    "source_root": "src/example",
                    "authoring": context,
                    "correspondence": configuration,
                    "omitted_facets": [],
                    "diagrams": [
                        {"diagram_id": tree["id"], "expected_revision": tree["revision"], "kind": "treeView-beta"},
                        {"diagram_id": uml["id"], "expected_revision": uml["revision"], "kind": "classDiagram"},
                    ],
                    "placements": [
                        {
                            "class_diagram_id": uml["id"],
                            "class_element_id": "service",
                            "tree_diagram_id": tree["id"],
                            "file_element_id": "service",
                            "scope_key": "python",
                            "source_owner": [],
                        },
                        {
                            "class_diagram_id": uml["id"],
                            "class_element_id": "record",
                            "tree_diagram_id": tree["id"],
                            "file_element_id": "models",
                            "scope_key": "python",
                            "source_owner": [],
                        },
                    ],
                }
            ],
        }

    def example_diagrams(
        self,
        value_type: dict[str, object] | None = None,
    ) -> tuple[dict[str, object], dict[str, object]]:
        tree = self.create_diagram_batch(
            "Example structure",
            "treeView-beta",
            [
                {"operation": "add_file", "arguments": {"id": "service", "label": "service.py"}},
                {"operation": "add_file", "arguments": {"id": "models", "label": "models.py"}},
            ],
        )
        uml = self.create_diagram_batch(
            "Example services",
            "classDiagram",
            [
                {
                    "operation": "add_class",
                    "arguments": {
                        "id": "service",
                        "label": "ExampleService",
                        "attributes": [
                            {
                                "name": "value",
                                "type": value_type or {"name": "String"},
                                "visibility": "public",
                                "static": False,
                            }
                        ],
                        "methods": [
                            {
                                "name": "execute",
                                "parameters": [{"name": "request", "type": {"name": "String"}}],
                                "return_type": {"name": "String"},
                                "visibility": "public",
                                "modifier": "instance",
                            }
                        ],
                    },
                },
                {"operation": "add_class", "arguments": {"id": "record", "label": "ExampleRecord"}},
            ],
        )
        return tree, uml

    def publish_example_architecture(
        self,
        coverage: str = "declared",
        value_type: dict[str, object] | None = None,
    ) -> dict[str, object]:
        tree, uml = self.example_diagrams(value_type)
        response = self.client.post(
            f"/api/projects/{self.project_id}/architecture-contract-publications",
            data=self.publication_body(tree, uml, coverage),
            content_type="application/json",
        )
        assert response.status_code == 201, response.json()
        return response.json()

    def accept_publication(self, publication: dict[str, object]) -> dict[str, object]:
        binding = self.client.get(f"/api/projects/{self.project_id}/operating-contract-binding")
        assert binding.status_code == 200, binding.json()
        value = binding.json()
        record_ids = [
            reference["id"]
            for reference in value["effective_revision"]["references"]
            if reference["kind"] == "guidance"
        ]
        response = self.client.post(
            f"/api/projects/operating-contracts/{value['contract']['id']}/revisions",
            data=previewed(
                self.client,
                f"/api/projects/operating-contracts/{value['contract']['id']}/revision-preview",
                {
                    "record_ids": record_ids,
                    "references": [
                        {
                            "kind": "architecture",
                            "id": publication["id"],
                            "authority": publication["authority"],
                            "revision": publication["revision"],
                        }
                    ],
                },
                example_reviewer(),
            ),
            content_type="application/json",
        )
        assert response.status_code == 201, response.json()
        return response.json()


def architecture_project_source(root: Path) -> None:
    directory = root / "src" / "example"
    directory.mkdir(parents=True, exist_ok=True)
    fixtures = Path(__file__).parents[3] / "fixtures" / "source"
    copyfile(fixtures / "conformance/python/baseline/service.py", directory / "service.py")
    copyfile(fixtures / "record_model.py.template", directory / "models.py")


def accept_health_architecture(
    client: Client,
    root: Path,
    resolution: dict,
    coverage: str = "declared",
) -> dict:
    architecture_project_source(root)
    diagram_set = client.post(
        "/api/diagram-sets",
        data={"title": "Example health architecture", "description": "Accepted example health contract."},
        content_type="application/json",
    )
    assert diagram_set.status_code == 201, diagram_set.json()
    fixture = ArchitectureContractFixture(
        client,
        resolution["project"]["id"],
        diagram_set.json()["id"],
    )
    publication = fixture.publish_example_architecture(coverage=coverage)
    fixture.accept_publication(publication)
    return resolution
