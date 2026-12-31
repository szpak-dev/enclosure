from copy import deepcopy
from http import HTTPStatus

import pytest
from django.test import Client

from ...fixtures import Project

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


def test_archived_manifest_survives_approved_diagram_deletion(project: Project, reviewer_client: Client) -> None:
    publication = project.publish([project.unit])
    before = project.manifest(publication)
    for diagram in (project.tree, project.classes):
        url = f"/api/diagrams/{diagram['id']}"
        required = project.api.client.delete(url)
        assert required.status_code == HTTPStatus.CONFLICT
        approval_id = required.json()["approval_request_id"]
        assert (
            reviewer_client.post(f"/api/security/approval-requests/{approval_id}/approvals").status_code
            == HTTPStatus.OK
        )
        assert project.api.client.delete(url).status_code == HTTPStatus.NO_CONTENT
    assert project.manifest(publication) == before


def test_public_openapi_exposes_publication_read_and_compile_operations(project: Project) -> None:
    paths = project.api.get("/api/openapi.json")["paths"]
    base = "/api/projects/{project_id}/architecture-contract-publications"
    assert paths[base]["post"]["operationId"] == "publish_project_architecture_contract"
    assert paths[base + "/{publication_id}"]["get"]["operationId"] == "get_project_architecture_contract"
    assert paths[base + "/{publication_id}/manifest"]["get"]["operationId"] == "compile_project_architecture_manifest"
    assert base + "/{publication_id}/comparisons" not in paths
