from copy import deepcopy
from http import HTTPStatus

import pytest

from ...fixtures import Factory, Project

pytestmark = pytest.mark.django_db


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
