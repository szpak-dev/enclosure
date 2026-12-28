from copy import deepcopy
from http import HTTPStatus

import pytest

from ...files_fixture import Files
from ...fixtures import Document, Project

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
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert changed["id"] in error["detail"] and "example-duplicate" in error["detail"]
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


def test_duplicate_paths_in_separate_tree_views_identify_both_files(project: Project) -> None:
    tree = project.authoring.tree("service.py")
    unit = deepcopy(project.unit)
    unit["key"] = "conflicting-files"
    unit["diagrams"].append({"diagram_id": tree["id"], "expected_revision": tree["revision"], "kind": tree["kind"]})
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert all(value in error["detail"] for value in (unit["key"], tree["id"], project.tree["id"], "example-file"))
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize("reverse", (False, True))
def test_file_cannot_be_a_parent_directory_in_another_view(project: Project, reverse: bool) -> None:
    tree = project.authoring.tree("src")
    nested = Files(project).tree(Document.SOURCE_TREE)
    unit = deepcopy(project.unit)
    for diagram in (tree, nested):
        unit["diagrams"].append(
            {"diagram_id": diagram["id"], "expected_revision": diagram["revision"], "kind": diagram["kind"]}
        )
    if reverse:
        unit["diagrams"].reverse()
    error = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert all(value in error["detail"] for value in (unit["key"], tree["id"], nested["id"], "example-file"))
    assert project.publish([project.unit])["version"] == 1
