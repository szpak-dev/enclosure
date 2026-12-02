from dataclasses import dataclass
from pathlib import Path

from django.test import Client

from .projects import discover, python_project, registration


@dataclass(frozen=True)
class ArchitectureContractFixture:
    client: Client
    project_id: str
    diagram_set_id: str

    def create_diagram(
        self,
        title: str,
        kind: str,
        operation: str,
        arguments: dict[str, object],
    ) -> dict[str, object]:
        created = self.client.post(
            f"/api/diagram-sets/{self.diagram_set_id}/diagram-batches",
            data={
                "title": title,
                "kind": kind,
                "commands": [{"operation": operation, "arguments": arguments}],
            },
            content_type="application/json",
        )
        assert created.status_code == 201
        diagram = self.client.get(f"/api/diagrams/{created.json()['diagram_id']}")
        assert diagram.status_code == 200
        return diagram.json()

    def create_diagram_batch(
        self,
        title: str,
        kind: str,
        commands: list[dict[str, object]],
    ) -> dict[str, object]:
        created = self.client.post(
            f"/api/diagram-sets/{self.diagram_set_id}/diagram-batches",
            data={"title": title, "kind": kind, "commands": commands},
            content_type="application/json",
        )
        assert created.status_code == 201, created.json()
        diagram = self.client.get(f"/api/diagrams/{created.json()['diagram_id']}")
        assert diagram.status_code == 200
        return diagram.json()

    def publication_body(
        self,
        tree: dict[str, object],
        uml: dict[str, object],
        coverage: str = "closed",
    ) -> dict[str, object]:
        return {
            "units": [
                {
                    "key": "application",
                    "diagram_set_id": self.diagram_set_id,
                    "source_root": "src/example",
                    "coverage": coverage,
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
                        },
                        {
                            "class_diagram_id": uml["id"],
                            "class_element_id": "record",
                            "tree_diagram_id": tree["id"],
                            "file_element_id": "models",
                        },
                    ],
                    "exclusions": [{"path": "generated", "reason": "Generated source."}],
                }
            ]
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
                                "type": value_type or {"name": "str"},
                                "visibility": "public",
                                "static": False,
                            }
                        ],
                        "methods": [
                            {
                                "name": "execute",
                                "parameters": [{"name": "request", "type": {"name": "str"}}],
                                "return_type": {"name": "str"},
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
            data={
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
            content_type="application/json",
        )
        assert response.status_code == 201, response.json()
        return response.json()


def create_architecture_contract_fixture(
    client: Client,
    dependencies: dict[str, str],
    root: Path,
) -> ArchitectureContractFixture:
    python_project(root)
    registered = client.post(
        "/api/projects",
        data=registration(discover(client, root), dependencies),
        content_type="application/json",
    )
    assert registered.status_code == 201
    diagram_set = client.post(
        "/api/diagram-sets",
        data={"title": "Example architecture", "description": "Accepted example contract diagrams."},
        content_type="application/json",
    )
    assert diagram_set.status_code == 201
    return ArchitectureContractFixture(client, registered.json()["project"]["id"], diagram_set.json()["id"])


def architecture_project_source(
    root: Path,
    request_annotation: str = "str",
    value_annotation: str = "str",
    duplicate_service_name: bool = False,
    include_execute: bool = True,
) -> None:
    source = root / "src" / "example" / "service.py"
    source.parent.mkdir(parents=True, exist_ok=True)
    execute = (
        (Path(__file__).parents[3] / "fixtures/source/execute.py.template")
        .read_text(encoding="utf-8")
        .format(request_annotation=request_annotation)
        if include_execute
        else ""
    )
    source.write_text(
        (Path(__file__).parents[3] / "fixtures/source/service.py.template")
        .read_text(encoding="utf-8")
        .removesuffix("\n")
        .format(value_annotation=value_annotation, execute=execute),
        encoding="utf-8",
    )
    model = root / "src" / "example" / "models.py"
    model.write_text(
        (Path(__file__).parents[3] / "fixtures/source/record_model.py.template").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    if duplicate_service_name:
        (root / "src" / "example" / "other.py").write_text(
            (Path(__file__).parents[3] / "fixtures/source/service_integer_value.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )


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
