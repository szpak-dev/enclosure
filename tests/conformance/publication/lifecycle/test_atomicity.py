from copy import deepcopy
from http import HTTPStatus

import pytest

from ...fixtures import Document, Factory, Language, Project

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("attack", ("stale", "root", "policy", "profile", "model"))
def test_last_unit_failure_leaves_no_publication(project: Project, factory: Factory, attack: str) -> None:
    accepted = project.activate()
    before = project.report()
    second_authoring = factory.authoring(Document.LARGE_MODEL) if attack == "model" else project.authoring
    tree = second_authoring.tree("service.py")
    classes = second_authoring.classes()
    second = factory.unit(second_authoring, tree, classes, factory.scope(Language.PYTHON))
    second["key"] = "example-second"
    first = {**project.unit, "authoring": project.authoring.context()}
    invalid = deepcopy(second)
    if attack == "stale":
        invalid["diagrams"][1]["expected_revision"] += 1
    elif attack != "model":
        scope = invalid["correspondence"]["scopes"][0]
        if attack == "root":
            scope["root"] = "src"
        elif attack == "policy":
            scope["scan_policy"]["follow_symlinks"] = True
        else:
            scope["profile"]["version"] = "example-different"
        invalid["correspondence"] = factory.configuration(second_authoring.model["revision"], [scope], [])
    project.api.post(
        project.publications_url(), project.publication_body([first, invalid]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert project.api.get(f"{project.publications_url()}/{accepted['id']}") == accepted
    assert project.report() == before
    if attack == "model":
        second = factory.unit(
            project.authoring,
            project.authoring.tree("service.py"),
            project.authoring.classes(),
            factory.scope(Language.PYTHON),
        )
        second["key"] = "example-second"
        first["authoring"] = project.authoring.context()
    recovered = project.publish([first, second])
    assert recovered["version"] == accepted["version"] + 1
    assert {unit["key"] for unit in project.manifest(recovered)["units"]} == {"example", "example-second"}
