from pathlib import Path

import pytest
from django.test import Client

from ...support import architecture_project_source, create_architecture_contract_fixture

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.fixture
def comparison_url(client: Client, dependencies: dict[str, str], tmp_path: Path) -> str:
    fixture = create_architecture_contract_fixture(client, dependencies, tmp_path)
    architecture_project_source(tmp_path)
    fixture.accept_publication(fixture.publish_example_architecture())
    workspaces = client.get(f"/api/projects/{fixture.project_id}/workspaces")
    assert workspaces.status_code == 200
    workspace = workspaces.json()["items"][0]
    return f"/api/projects/{fixture.project_id}/workspaces/{workspace['id']}/health-violations"


class TestArchitectureComparisonAttacks:
    @pytest.mark.parametrize("annotation", ["int", "String", "list[str]"])
    def test_named_types_are_compared_exactly(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
        annotation: str,
    ) -> None:
        architecture_project_source(tmp_path, value_annotation=annotation)
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["conclusion"] == "does_not_conform"
        assert comparison["failed_count"] == 1
        finding = comparison["findings"][0]
        assert finding["kind"] == "mismatched"
        assert finding["assertion_id"].endswith(":property:value")
        difference = finding["differences"][0]
        assert difference["kind"] == "type"
        assert difference["expected"] == {"name": "str", "arguments": []}
        assert difference["observed"]["form"]["name"] == annotation.split("[")[0]

    @pytest.mark.parametrize(
        "change,ending",
        [
            ("class", "ExampleService"),
            ("property", "value"),
            ("method", "execute"),
        ],
    )
    def test_reports_missing_symbols_in_the_placed_file(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
        change: str,
        ending: str,
    ) -> None:
        source = tmp_path / "src/example/service.py"
        original = source.read_text()
        if change == "class":
            (tmp_path / "src/example/other.py").write_text(original)
            source.write_text("class OtherService:\n    pass\n")
        elif change == "property":
            source.write_text(original.replace("    value: str\n", ""))
        else:
            architecture_project_source(tmp_path, include_execute=False)
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["conclusion"] == "does_not_conform"
        assert any(item["kind"] == "missing" and item["coordinate"].endswith(ending) for item in comparison["findings"])

    @pytest.mark.parametrize("parameters", ["renamed: str", "request: str, extra: int", ""])
    def test_parameter_names_and_count_are_not_inferred(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
        parameters: str,
    ) -> None:
        source = tmp_path / "src/example/service.py"
        source.write_text(
            source.read_text().replace("self, request: str", "self" + (", " + parameters if parameters else ""))
        )
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["conclusion"] == "does_not_conform"
        assert any(
            difference["kind"] == "parameters"
            for item in comparison["findings"]
            if item["kind"] == "mismatched"
            for difference in item["differences"]
        )

    def test_absent_annotation_is_a_failure(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
    ) -> None:
        source = tmp_path / "src/example/service.py"
        source.write_text(source.read_text().replace("request: str", "request"))
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["conclusion"] == "does_not_conform"
        finding = next(item for item in comparison["findings"] if item["kind"] == "missing_type")
        assert finding["coordinate"].endswith("execute.parameters[0].type")
        assert finding["observed"]["form"]["kind"] == "absent"

    @pytest.mark.parametrize(
        "annotation,kind",
        [
            ("str | int", "union"),
            ("typing.Callable[[str], int]", "callable"),
        ],
    )
    def test_other_type_forms_are_explicitly_unverified(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
        annotation: str,
        kind: str,
    ) -> None:
        architecture_project_source(tmp_path, value_annotation=annotation)
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        report = response.json()
        comparison = report["comparison"]
        assert report["healthy"] is False
        assert comparison["conclusion"] == "unverified"
        assert comparison["failed_count"] == 0
        assert comparison["unverified_count"] == 1
        finding = comparison["findings"][0]
        assert finding["kind"] == "unsupported_type"
        assert finding["observed"]["root"]["form"]["kind"] == kind
        assert finding["observed"]["root"]["children"]
        assert "limitations" in finding["observed"]

    def test_return_type_drift_is_reported_at_the_return_coordinate(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
    ) -> None:
        source = tmp_path / "src/example/service.py"
        source.write_text(source.read_text().replace("-> str", "-> int"))
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["conclusion"] == "does_not_conform"
        difference = comparison["findings"][0]["differences"][0]
        assert difference["coordinate"].endswith("execute.return_type")
        assert difference["expected"]["name"] == "str"
        assert difference["observed"]["form"]["name"] == "int"

    @pytest.mark.parametrize("keep_property", [False, True])
    def test_incomplete_property_inventory_is_unverified_instead_of_inventing_absence(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
        keep_property: bool,
    ) -> None:
        source = tmp_path / "src/example/service.py"
        content = source.read_text().replace(
            "    value: str", "    counter = 0\n    counter += 1" + ("\n    value: str" if keep_property else "")
        )
        source.write_text(content)
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        report = response.json()
        comparison = report["comparison"]
        assert report["healthy"] is False
        assert comparison["conclusion"] == "unverified", comparison
        assert comparison["failed_count"] == 0
        finding = next(item for item in comparison["findings"] if item["kind"] == "unverified_inventory")
        assert finding["coordinate"].endswith(":properties")
        assert finding["inventory"]["status"] not in ("complete", "not_applicable")
        assert finding["inventory"]["limitations"]
        assert not any(item["kind"] == "missing" for item in comparison["findings"])

    def test_parameter_order_is_part_of_the_accepted_signature(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        fixture = create_architecture_contract_fixture(client, dependencies, tmp_path)
        architecture_project_source(tmp_path)
        source = tmp_path / "src/example/service.py"
        source.write_text(source.read_text().replace("request: str", "context: str, request: str"))
        tree, _ = fixture.example_diagrams()
        uml = fixture.create_diagram_batch(
            "Example signatures",
            "classDiagram",
            [
                {
                    "operation": "add_class",
                    "arguments": {
                        "id": "service",
                        "label": "ExampleService",
                        "methods": [
                            {
                                "name": "execute",
                                "parameters": [
                                    {"name": "request", "type": {"name": "str"}},
                                    {"name": "context", "type": {"name": "str"}},
                                ],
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
        publication = client.post(
            f"/api/projects/{fixture.project_id}/architecture-contract-publications",
            data=fixture.publication_body(tree, uml),
            content_type="application/json",
        )
        assert publication.status_code == 201, publication.json()
        fixture.accept_publication(publication.json())
        workspace = client.get(f"/api/projects/{fixture.project_id}/workspaces").json()["items"][0]
        response = client.get(f"/api/projects/{fixture.project_id}/workspaces/{workspace['id']}/health-violations")
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["conclusion"] == "does_not_conform"
        difference = comparison["findings"][0]["differences"][0]
        assert difference["kind"] == "parameters"
        assert [item["name"] for item in difference["expected"]] == ["request", "context"]
        assert [item["binding"]["name"] for item in difference["observed"]] == ["context", "request"]


class TestArchitectureComparisonInvariants:
    @pytest.mark.parametrize("view_type", ["int", "str"])
    def test_repeated_class_views_check_their_own_members_in_a_shared_file(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
        view_type: str,
    ) -> None:
        fixture = create_architecture_contract_fixture(client, dependencies, tmp_path)
        architecture_project_source(tmp_path)
        source = tmp_path / "src/example/service.py"
        model = tmp_path / "src/example/models.py"
        source.write_text(source.read_text() + "\n\n" + model.read_text())
        model.write_text("")
        tree, uml = fixture.example_diagrams()
        view = fixture.create_diagram(
            "Example property view",
            "classDiagram",
            "add_class",
            {
                "id": "service",
                "label": "ExampleService",
                "attributes": [
                    {
                        "name": "value",
                        "type": {"name": view_type},
                        "visibility": "public",
                        "static": False,
                    }
                ],
            },
        )
        body = fixture.publication_body(tree, uml)
        unit = body["units"][0]
        unit["placements"][1]["file_element_id"] = "service"
        unit["diagrams"].append(
            {"diagram_id": view["id"], "expected_revision": view["revision"], "kind": "classDiagram"}
        )
        unit["placements"].append(
            {
                "class_diagram_id": view["id"],
                "class_element_id": "service",
                "tree_diagram_id": tree["id"],
                "file_element_id": "service",
            }
        )
        published = client.post(
            f"/api/projects/{fixture.project_id}/architecture-contract-publications",
            data=body,
            content_type="application/json",
        )
        assert published.status_code == 201, published.json()
        assert published.json()["units"][0]["placements"] == unit["placements"]
        fixture.accept_publication(published.json())
        workspace = client.get(f"/api/projects/{fixture.project_id}/workspaces").json()["items"][0]
        response = client.get(f"/api/projects/{fixture.project_id}/workspaces/{workspace['id']}/health-violations")
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["unverified_count"] == 0
        if view_type == "int":
            assert comparison["conclusion"] == "does_not_conform"
            assert comparison["failed_count"] == 1
            finding = comparison["findings"][0]
            assert finding["kind"] == "mismatched"
            assert finding["assertion_id"] == f"application:{view['id']}:service:property:value"
            assert finding["differences"][0]["expected"] == {"name": "int", "arguments": []}
            assert finding["differences"][0]["observed"]["form"]["name"] == "str"
        else:
            assert comparison["conclusion"] == "conforms"
            assert comparison["findings"] == []
            assert comparison["failed_count"] == 0

    def test_same_named_class_in_another_file_does_not_change_binding(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
    ) -> None:
        architecture_project_source(tmp_path, duplicate_service_name=True)
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        assert response.json()["comparison"]["conclusion"] == "conforms"

    def test_source_change_invalidates_comparison_and_recovery_restores_it(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
    ) -> None:
        baseline = client.get(comparison_url).json()
        architecture_project_source(tmp_path, request_annotation="int")
        changed = client.get(comparison_url).json()
        architecture_project_source(tmp_path)
        restored = client.get(comparison_url).json()
        assert baseline["comparison"]["conclusion"] == "conforms"
        assert changed["comparison"]["conclusion"] == "does_not_conform"
        assert changed["comparison"]["contract_digest"] == baseline["comparison"]["contract_digest"]
        assert changed["comparison"]["source_digest"] != baseline["comparison"]["source_digest"]
        assert changed["revision"] != baseline["revision"]
        assert restored == baseline

    def test_structural_pages_are_complete_and_reject_a_changed_source_revision(
        self,
        client: Client,
        tmp_path: Path,
        comparison_url: str,
    ) -> None:
        architecture_project_source(tmp_path, value_annotation="int", request_annotation="int")
        source = tmp_path / "src/example/service.py"
        source.write_text(source.read_text().replace("-> str", "-> int"))
        response = client.get(comparison_url)
        assert response.status_code == 200, response.json()
        report = response.json()
        assert len(report["comparison"]["findings"]) == 3
        url = comparison_url.removesuffix("health-violations") + "architecture-health-findings"
        findings = []
        for offset in range(3):
            page = client.get(url, data={"expected_revision": report["revision"], "offset": offset, "limit": 1})
            assert page.status_code == 200, page.json()
            value = page.json()
            assert value["total"] == 3
            assert value["next_offset"] == offset + 1
            assert value["has_more"] is (offset < 2)
            findings.extend(value["items"])
        assert findings == report["comparison"]["findings"]
        architecture_project_source(tmp_path)
        stale = client.get(url, data={"expected_revision": report["revision"], "offset": 1, "limit": 1})
        assert stale.status_code == 422
        assert stale.json() == {
            "detail": "Project health changed; check it again before requesting architecture findings."
        }


class TestArchitectureComparisonHappyPaths:
    @pytest.mark.parametrize(
        "annotation,expected",
        [
            ("str", {"name": "str"}),
            (
                "dict[str, list[int]]",
                {"name": "dict", "arguments": [{"name": "str"}, {"name": "list", "arguments": [{"name": "int"}]}]},
            ),
        ],
    )
    def test_named_type_trees_conform_without_global_capability_false_negatives(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
        annotation: str,
        expected: dict[str, object],
    ) -> None:
        fixture = create_architecture_contract_fixture(client, dependencies, tmp_path)
        architecture_project_source(tmp_path, value_annotation=annotation)
        fixture.accept_publication(fixture.publish_example_architecture(value_type=expected))
        workspace = client.get(f"/api/projects/{fixture.project_id}/workspaces").json()["items"][0]
        response = client.get(f"/api/projects/{fixture.project_id}/workspaces/{workspace['id']}/health-violations")
        assert response.status_code == 200, response.json()
        comparison = response.json()["comparison"]
        assert comparison["conclusion"] == "conforms", comparison
        assert comparison["findings"] == []
        assert comparison["failed_count"] == comparison["unverified_count"] == 0
        assert comparison["digest_algorithm"] == "sha256"
        assert len(comparison["digest"]) == 64
