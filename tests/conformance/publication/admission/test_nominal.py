from copy import deepcopy
from http import HTTPStatus

import pytest

from ...fixtures import Factory, Project

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "attack",
    ("blank-id", "empty-owners", "blank-owner", "blank-name", "root", "primitive", "collision"),
)
def test_invalid_nominal_binding_cannot_consume_a_version(project: Project, factory: Factory, attack: str) -> None:
    unit = deepcopy(project.unit)
    (scope,) = unit["correspondence"]["scopes"]
    binding = {
        "id": " " if attack == "blank-id" else "example-token",
        "universal_identity": {"namespace": "example", "key": "ExampleToken"},
        "source": {
            "scope_key": scope["key"],
            "path": scope["root"] if attack == "root" else "src/example/service.py",
            "owners": [] if attack == "empty-owners" else [" " if attack == "blank-owner" else "ExampleService"],
            "name": "str" if attack == "collision" else " " if attack == "blank-name" else "ExampleToken",
        },
        "profile": scope["profile"],
    }
    if attack == "primitive":
        binding["universal_identity"] = {"namespace": "uml.core", "key": "String"}
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    rejected = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert "Nominal binding" in rejected["detail"]
    assert project.publish([project.unit])["version"] == 1
