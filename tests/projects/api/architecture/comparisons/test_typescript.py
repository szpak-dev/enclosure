from pathlib import Path

import pytest
from django.test import Client

from ...support import ArchitectureContractFixture, discover, registration

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "annotation,conclusion,form",
    [
        ("number", "does_not_conform", "named"),
        ("string[]", "unverified", "array"),
        ("string | number", "unverified", "union"),
        ("(item: string) => string", "unverified", "callable"),
        ("string", "unverified", "parameter_pattern"),
        ("string", "conforms", "named"),
    ],
)
def test_typescript_conformance_preserves_source_type_forms(
    client: Client,
    dependencies: dict[str, str],
    tmp_path: Path,
    annotation: str,
    conclusion: str,
    form: str,
) -> None:
    (tmp_path / "package-lock.json").write_text("{}")
    source = tmp_path / "src/example"
    source.mkdir(parents=True)
    parameters = "{request}: {request: string}" if form == "parameter_pattern" else "request: string"
    (source / "service.ts").write_text(
        "export class ExampleService {\n"
        f"    value: {annotation};\n"
        f"    execute({parameters}): string {{ return request; }}\n"
        "}\n"
    )
    resolution_response = client.post(
        "/api/projects", data=registration(discover(client, tmp_path), dependencies), content_type="application/json"
    )
    assert resolution_response.status_code == 201, resolution_response.json()
    resolution = resolution_response.json()
    diagram_set = client.post(
        "/api/diagram-sets",
        data={"title": "Example TypeScript", "description": "Example contract."},
        content_type="application/json",
    )
    assert diagram_set.status_code == 201, diagram_set.json()
    fixture = ArchitectureContractFixture(client, resolution["project"]["id"], diagram_set.json()["id"])
    tree = fixture.create_diagram(
        "Example files", "treeView-beta", "add_file", {"id": "service", "label": "service.ts"}
    )
    uml = fixture.create_diagram(
        "Example symbols",
        "classDiagram",
        "add_class",
        {
            "id": "service",
            "label": "ExampleService",
            "attributes": [{"name": "value", "type": {"name": "string"}, "visibility": "public", "static": False}],
            "methods": [
                {
                    "name": "execute",
                    "parameters": [{"name": "request", "type": {"name": "string"}}],
                    "return_type": {"name": "string"},
                    "visibility": "public",
                    "modifier": "instance",
                }
            ],
        },
    )
    body = fixture.publication_body(tree, uml)
    body["units"][0]["placements"] = body["units"][0]["placements"][:1]
    publication = client.post(
        f"/api/projects/{fixture.project_id}/architecture-contract-publications",
        data=body,
        content_type="application/json",
    )
    assert publication.status_code == 201, publication.json()
    fixture.accept_publication(publication.json())
    response = client.get(
        f"/api/projects/{fixture.project_id}/workspaces/{resolution['workspace']['id']}/health-violations"
    )
    assert response.status_code == 200, response.json()
    comparison = response.json()["comparison"]
    assert comparison["conclusion"] == conclusion, comparison
    if form == "parameter_pattern":
        assert response.json()["healthy"] is False
        assert comparison["failed_count"] == 0
        finding = next(item for item in comparison["findings"] if item["kind"] == "unsupported_parameter")
        assert finding["coordinate"].endswith("execute.parameters[0]")
        assert finding["observed"]["binding"]["kind"] == "pattern"
    elif conclusion == "unverified":
        assert response.json()["healthy"] is False
        assert comparison["failed_count"] == 0
        finding = next(item for item in comparison["findings"] if item["kind"] == "unsupported_type")
        assert finding["observed"]["root"]["form"]["kind"] == form
    elif conclusion == "does_not_conform":
        difference = comparison["findings"][0]["differences"][0]
        assert difference["expected"]["name"] == "string"
        assert difference["observed"]["form"]["name"] == "number"
    else:
        assert comparison["findings"] == []
