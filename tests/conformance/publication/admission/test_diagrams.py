from copy import deepcopy
from http import HTTPStatus

import pytest
from pydantic import JsonValue

from ...fixtures import Factory, Project

pytestmark = pytest.mark.django_db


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
