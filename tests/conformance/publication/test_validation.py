from copy import deepcopy
from http import HTTPStatus

import pytest
from pydantic import JsonValue

from ..fixtures import Factory, Project

pytestmark = pytest.mark.django_db


def test_warm_manifest_preserves_project_ownership(project: Project, fresh_project: Project) -> None:
    publication = project.publish([project.unit])
    manifest = project.manifest(publication)
    foreign_publication = fresh_project.publish([fresh_project.unit])
    foreign_manifest = fresh_project.manifest(foreign_publication)

    project.api.get(
        f"{fresh_project.publications_url()}/{publication['id']}/manifest",
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    project.api.get(
        f"{project.publications_url()}/{foreign_publication['id']}/manifest",
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    assert project.manifest(publication) == manifest
    assert fresh_project.manifest(foreign_publication) == foreign_manifest


@pytest.mark.parametrize(
    "change",
    (
        {"expected_revision": 999},
        {"diagram_id": "example-missing"},
        {"kind": "classDiagram"},
    ),
)
def test_invalid_diagram_members_do_not_consume_a_version(project: Project, change: dict[str, JsonValue]) -> None:
    unit = deepcopy(project.unit)
    unit["key"] = "broken-diagram"
    unit["diagrams"][0].update(change)
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert unit["key"] in error["detail"] and unit["diagrams"][0]["diagram_id"] in error["detail"]
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize(
    "field", ("class_element_id", "file_element_id", "class_diagram_id", "tree_diagram_id", "scope_key")
)
def test_unresolved_placement_is_rejected(project: Project, field: str) -> None:
    unit = deepcopy(project.unit)
    unit["key"] = "broken-placement"
    unit["placements"][0][field] = "example-missing"
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert unit["key"] in error["detail"] and "example-missing" in error["detail"]
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize("count", (0, 2))
def test_each_class_view_requires_exactly_one_placement(project: Project, count: int) -> None:
    unit = deepcopy(project.unit)
    unit["placements"] *= count
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert project.classes["id"] in error["detail"] and "example-service" in error["detail"]
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize("path", ("../example", "/example", "src//example", "src/./example", "src\\example"))
def test_noncanonical_roots_are_rejected(project: Project, path: str) -> None:
    unit = deepcopy(project.unit)
    unit["source_root"] = path
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize("path", (".", "../example", "/example", "example//generated"))
def test_invalid_coverage_exclusions_are_rejected(project: Project, path: str) -> None:
    unit = deepcopy(project.unit)
    project.inventory["exclusions"] = [{"path": path, "reason": "Example exclusion."}]
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    project.inventory["exclusions"] = []
    assert project.publish([project.unit])["version"] == 1


def test_duplicate_diagram_and_duplicate_unit_are_rejected(project: Project) -> None:
    unit = deepcopy(project.unit)
    unit["diagrams"].append(unit["diagrams"][0])
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    project.api.post(
        project.publications_url(),
        project.publication_body([project.unit, project.unit]),
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    assert project.publish([project.unit])["version"] == 1


def test_draft_tree_is_not_publishable(project: Project) -> None:
    draft = project.authoring.empty("treeView-beta")
    unit = deepcopy(project.unit)
    unit["diagrams"][0].update(diagram_id=draft["id"], expected_revision=draft["revision"])
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_foreign_diagram_is_not_publishable(project: Project, factory: Factory) -> None:
    foreign = factory.authoring().tree("service.py")
    unit = deepcopy(project.unit)
    unit["diagrams"][0].update(diagram_id=foreign["id"], expected_revision=foreign["revision"])
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_scope_must_contain_its_placed_file(project: Project, factory: Factory) -> None:
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    scope["root"] = "src/other"
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_altered_configuration_digest_is_rejected(project: Project) -> None:
    unit = deepcopy(project.unit)
    unit["correspondence"]["digest"] = "example-altered"
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_stale_authoring_context_is_rejected_and_refreshed_context_recovers(project: Project) -> None:
    project.authoring.classes()
    project.api.post(
        project.publications_url(), project.publication_body([project.unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    unit = deepcopy(project.unit)
    unit["authoring"] = project.authoring.context()
    assert project.publish([unit])["version"] == 1


def test_archived_publication_and_manifest_survive_source_diagram_edits(project: Project) -> None:
    publication = project.publish([project.unit])
    manifest = project.manifest(publication)
    url = f"{project.publications_url()}/{publication['id']}"
    before = project.api.get(url)
    project.authoring.apply(
        project.tree, [{"operation": "add_file", "arguments": {"id": "example-other", "label": "other.py"}}]
    )
    assert project.api.get(url) == before
    assert project.manifest(publication) == manifest
    assert publication["version"] == 1
    assert publication["units"][0]["authoring"] == project.unit["authoring"]
    assert publication["units"][0]["correspondence"] == project.unit["correspondence"]


def test_manifest_contains_universal_types_and_explicit_placements(project: Project) -> None:
    publication = project.publish([project.unit])
    manifest = project.manifest(publication)
    assert project.manifest(publication) == manifest
    unit = manifest["units"][0]
    prop = next(item for item in unit["assertions"] if item["kind"] == "property")
    assert prop["name"] == "value"
    assert prop["type"] == {
        "kind": "asserted",
        "reference": {"declaration": {"namespace": "uml.core", "key": "String"}, "arguments": []},
    }
    operation = next(item["operation"] for item in unit["assertions"] if item["kind"] == "method")
    assert operation["name"] == "execute"
    assert operation["parameters"] == [{"position": 0, "name": "request", "type": prop["type"]}]
    assert operation["result"] == {"kind": "value", "type": prop["type"]["reference"]}
    assert {item["path"] for item in unit["assertions"] if item["kind"] == "file"} == {"src/example/service.py"}
    assert unit["placements"] == publication["units"][0]["placements"]


@pytest.mark.parametrize(
    "label", ("../service.py", "/service.py", "src//service.py", "src/./service.py", "src\\service.py")
)
def test_tree_file_paths_cannot_escape_or_alias_source_coordinates(project: Project, label: str) -> None:
    collection = f"/api/diagram-sets/{project.authoring.diagram_set_id}/diagrams"
    before = project.api.get(collection)
    project.api.post(
        f"/api/diagram-sets/{project.authoring.diagram_set_id}/diagram-batches",
        {
            "title": "Example path attack",
            "kind": "treeView-beta",
            "commands": [{"operation": "add_file", "arguments": {"id": "example-file", "label": label}}],
        },
        HTTPStatus.UNPROCESSABLE_ENTITY,
    )
    assert project.api.get(collection) == before
    assert project.publish([project.unit])["version"] == 1


def test_unknown_nominal_target_is_rejected_before_publication(project: Project, factory: Factory) -> None:
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    binding = {
        "id": "example-unknown",
        "universal_identity": {"namespace": "example", "key": "Absent"},
        "source": {
            "scope_key": scope["key"],
            "path": "src/example/service.py",
            "owners": ["ExampleService"],
            "name": "ExampleToken",
        },
        "profile": scope["profile"],
    }
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_archived_manifest_survives_approved_diagram_deletion(project: Project) -> None:
    publication = project.publish([project.unit])
    before = project.manifest(publication)
    for diagram in (project.tree, project.classes):
        url = f"/api/diagrams/{diagram['id']}"
        required = project.api.client.delete(url)
        assert required.status_code == HTTPStatus.CONFLICT
        approval_id = required.json()["approval_request_id"]
        project.api.post(f"/api/security/approval-requests/{approval_id}/approvals", {}, HTTPStatus.OK)
        assert project.api.client.delete(url).status_code == HTTPStatus.NO_CONTENT
    assert project.manifest(publication) == before


def test_public_openapi_exposes_publication_read_and_compile_operations(project: Project) -> None:
    paths = project.api.get("/api/openapi.json")["paths"]
    base = "/api/projects/{project_id}/architecture-contract-publications"
    assert paths[base]["post"]["operationId"] == "publish_project_architecture_contract"
    assert paths[base + "/{publication_id}"]["get"]["operationId"] == "get_project_architecture_contract"
    assert paths[base + "/{publication_id}/manifest"]["get"]["operationId"] == "compile_project_architecture_manifest"
    assert base + "/{publication_id}/comparisons" not in paths
