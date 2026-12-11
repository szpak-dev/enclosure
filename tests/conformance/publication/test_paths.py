from copy import deepcopy
from http import HTTPStatus

import pytest

from ..fixtures import Project

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_duplicate_file_paths_cannot_be_published(project: Project) -> None:
    accepted = project.activate()
    before = project.report()
    project.authoring.apply(
        project.tree, [{"operation": "add_file", "arguments": {"id": "example-duplicate", "label": "service.py"}}]
    )
    changed = project.authoring.diagram(project.tree["id"])
    unit = deepcopy(project.unit)
    unit["diagrams"][0]["expected_revision"] = changed["revision"]
    project.api.post(project.publications_url(), {"units": [unit]}, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.report() == before
    project.authoring.apply(
        changed, [{"operation": "remove_element", "arguments": {"id": "example-duplicate", "cascade": False}}]
    )
    restored = project.authoring.diagram(project.tree["id"])
    unit["diagrams"][0]["expected_revision"] = restored["revision"]
    published = project.publish([unit])
    assert published["version"] == accepted["version"] + 1
    manifest = project.manifest(published)
    files = [item for item in manifest["units"][0]["assertions"] if item["kind"] == "file"]
    assert len(files) == 1
    assert files[0]["element_id"] == "example-file"
    assert files[0]["path"] == "src/example/service.py"
