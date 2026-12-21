from copy import deepcopy
from http import HTTPStatus
from pathlib import Path

import pytest

from ..fixtures import Document, Factory, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("transition", ("remove_type", "remove_binding"))
def test_incompatible_context_blocks_new_content(factory: Factory, tmp_path: Path, transition: str) -> None:
    project = factory.project(tmp_path, document=Document.TOKEN_CLASS, source=Source.TOKEN)
    scope = project.unit["correspondence"]["scopes"][0]
    nominal = {
        "id": "example-token",
        "universal_identity": {"namespace": "example", "key": "ExampleToken"},
        "source": {
            "scope_key": scope["key"],
            "path": "src/example/service.py",
            "owners": ["ExampleService"],
            "name": "ExampleToken",
        },
        "profile": scope["profile"],
    }
    unit = {
        **project.unit,
        "correspondence": factory.configuration(project.authoring.model["revision"], [scope], [nominal]),
    }
    accepted = project.publish([unit])
    project.accept(accepted)
    before = project.report()
    manifest = project.manifest(accepted)
    original = project.authoring.context()
    model = (
        project.api.post("/api/diagrams/universal-models", project.documents.read(Document.REDUCED_MODEL))
        if transition == "remove_type"
        else project.authoring.model
    )
    bindings = [] if transition == "remove_binding" else original["bindings"]
    url = f"/api/diagram-sets/{project.authoring.diagram_set_id}/authoring-model"
    changed = project.api.put(
        url,
        {
            "expected_context_revision": original["revision"],
            "model_revision": model["revision"],
            "bindings": bindings,
        },
    )
    commands = [
        {
            "operation": "update_element",
            "arguments": {
                "id": "example-service",
                "kind": "class",
                "changes": {
                    "attributes": project.documents.read(Document.TOKEN_CLASS)["commands"][0]["arguments"]["attributes"]
                },
            },
        }
    ]
    project.authoring.apply(project.classes, commands, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.authoring.diagram(project.classes["id"]) == project.classes
    invalid = deepcopy(unit)
    invalid["authoring"] = changed
    invalid["correspondence"] = factory.configuration(model["revision"], [scope], [nominal])
    project.api.post(project.publications_url(), project.publication_body([invalid]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.authoring.context() == changed
    assert project.manifest(accepted) == manifest
    assert project.report() == before
    restored = project.api.put(
        url,
        {
            "expected_context_revision": changed["revision"],
            "model_revision": original["model"]["revision"],
            "bindings": original["bindings"],
        },
    )
    assert restored == original
    assert project.report() == before
    assert project.publish([{**unit, "key": "example-restored"}])["version"] == accepted["version"] + 1
    updated = project.authoring.apply(project.classes, commands)
    assert updated["revision"] == project.classes["revision"] + 1
