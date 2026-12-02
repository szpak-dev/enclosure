import json
from hashlib import sha256
from pathlib import Path

import pytest
from django.test import Client

from ...support import create_architecture_contract_fixture

pytestmark = pytest.mark.django_db


class TestArchitectureContractAttacks:
    @pytest.mark.parametrize("attack", ["draft", "kind", "revision", "missing", "duplicate", "exclusion", "unknown"])
    def test_rejects_invalid_members_without_consuming_a_version(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
        attack: str,
    ) -> None:
        fixture = create_architecture_contract_fixture(client, dependencies, tmp_path)
        tree, uml = fixture.example_diagrams()
        body = fixture.publication_body(tree, uml)
        unit = body["units"][0]
        if attack == "draft":
            draft = client.post(
                f"/api/diagram-sets/{fixture.diagram_set_id}/diagrams",
                data={"title": "Draft structure", "kind": "treeView-beta"},
                content_type="application/json",
            ).json()
            unit["diagrams"][0]["diagram_id"] = draft["id"]
            unit["diagrams"][0]["expected_revision"] = draft["revision"]
        elif attack == "kind":
            entity = fixture.create_diagram(
                "Example records", "erDiagram", "add_entity", {"id": "record", "label": "EXAMPLE_RECORD"}
            )
            unit["diagrams"][0]["diagram_id"] = entity["id"]
            unit["diagrams"][0]["expected_revision"] = entity["revision"]
        elif attack == "revision":
            unit["diagrams"][0]["expected_revision"] += 1
        elif attack == "missing":
            unit["diagrams"][0]["diagram_id"] = "missing"
        elif attack == "duplicate":
            unit["diagrams"].append(unit["diagrams"][1])
        elif attack == "exclusion":
            unit["exclusions"] = [{"path": "../generated", "reason": "Outside the unit."}]
        else:
            unit["diagrams"][0]["unexpected"] = True
        url = f"/api/projects/{fixture.project_id}/architecture-contract-publications"
        rejected = client.post(url, data=body, content_type="application/json")
        assert rejected.status_code == 422, rejected.json()
        recovered = client.post(url, data=fixture.publication_body(tree, uml), content_type="application/json")
        assert recovered.status_code == 201, recovered.json()
        assert recovered.json()["version"] == 1

    @pytest.mark.parametrize("attack", ["missing", "duplicate", "unknown_class", "unknown_file", "wrong_diagram"])
    def test_rejects_ambiguous_or_unresolved_class_placements(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
        attack: str,
    ) -> None:
        fixture = create_architecture_contract_fixture(client, dependencies, tmp_path)
        tree, uml = fixture.example_diagrams()
        body = fixture.publication_body(tree, uml)
        placements = body["units"][0]["placements"]
        if attack == "missing":
            placements.pop()
        elif attack == "duplicate":
            placements.append(placements[0])
        elif attack == "unknown_class":
            placements[0]["class_element_id"] = "absent"
        elif attack == "unknown_file":
            placements[0]["file_element_id"] = "absent"
        else:
            placements[0]["tree_diagram_id"] = uml["id"]
        url = f"/api/projects/{fixture.project_id}/architecture-contract-publications"
        rejected = client.post(url, data=body, content_type="application/json")
        assert rejected.status_code == 422, rejected.json()
        recovered = client.post(url, data=fixture.publication_body(tree, uml), content_type="application/json")
        assert recovered.status_code == 201, recovered.json()
        assert recovered.json()["version"] == 1


class TestArchitectureContractHappyPaths:
    def test_publishes_immutable_project_architecture_contract_evidence(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        fixture = create_architecture_contract_fixture(client, dependencies, tmp_path)
        tree, uml = fixture.example_diagrams()
        response = client.post(
            f"/api/projects/{fixture.project_id}/architecture-contract-publications",
            data=fixture.publication_body(tree, uml),
            content_type="application/json",
        )
        assert response.status_code == 201, response.json()
        publication = response.json()
        paths = client.get("/api/openapi.json").json()["paths"]
        base = "/api/projects/{project_id}/architecture-contract-publications"
        assert paths[base]["post"]["operationId"] == "publish_project_architecture_contract"
        assert paths[base + "/{publication_id}"]["get"]["operationId"] == "get_project_architecture_contract"
        assert (
            paths[base + "/{publication_id}/manifest"]["get"]["operationId"] == "compile_project_architecture_manifest"
        )
        assert base + "/{publication_id}/comparisons" not in paths
        assert publication["project_id"] == fixture.project_id
        assert publication["version"] == 1
        assert publication["authority"] == f"project:{fixture.project_id}:architecture-contract"
        assert len(publication["revision"]) == 64
        unit = publication["units"][0]
        assert unit["source_root"] == "src/example"
        assert unit["coverage"] == "closed"
        assert unit["exclusions"] == [{"path": "generated", "reason": "Generated source."}]
        assert unit["placements"] == fixture.publication_body(tree, uml)["units"][0]["placements"]
        assert [item["kind"] for item in unit["diagrams"]] == ["treeView-beta", "classDiagram"]
        for item in unit["diagrams"]:
            canonical = json.dumps(item["snapshot"], ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            assert item["snapshot_digest"] == sha256(canonical.encode()).hexdigest()
            assert item["snapshot_version"] >= 1
            assert len(item["registry_fingerprint"]) == 64
        changed = client.post(
            f"/api/diagrams/{uml['id']}/commands",
            data={
                "expected_revision": uml["revision"],
                "operation": "add_class",
                "arguments": {"id": "repository", "label": "ExampleRepository"},
            },
            content_type="application/json",
        )
        assert changed.status_code == 200, changed.json()
        stored = client.get(
            f"/api/projects/{fixture.project_id}/architecture-contract-publications/{publication['id']}"
        )
        assert stored.status_code == 200
        assert stored.json() == publication
