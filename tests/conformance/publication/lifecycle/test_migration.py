from copy import deepcopy
from http import HTTPStatus

import pytest

from ...fixtures import Conclusion, Document, Documents, Factory, Project

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_vocabulary_upgrade_and_rollback_preserve_the_archived_manifest(project: Project, factory: Factory) -> None:
    first = project.activate()
    archived = project.manifest(first)
    before = project.report()["comparison"]
    original = project.authoring.context()
    candidate = Documents(vocabulary="v2").read(Document.MODEL)
    model = project.api.post("/api/diagrams/universal-models", candidate)
    unit = deepcopy(project.unit)
    unit["authoring"] = project.api.put(
        f"/api/diagram-sets/{project.authoring.diagram_set_id}/authoring-model",
        {
            "expected_context_revision": original["revision"],
            "model_revision": model["revision"],
            "bindings": original["bindings"],
        },
    )
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.manifest(first) == archived
    unit["correspondence"] = factory.configuration(model["revision"], unit["correspondence"]["scopes"], [], "v2")
    second = project.publish([unit])
    assert second["version"] == first["version"] + 1
    assert project.report()["comparison"] == before
    project.accept(second)
    after = project.report()["comparison"]
    assert after["conclusion"] == Conclusion.CONFORMS
    assert after["inputs"]["model_revision"] == model["revision"]
    assert after["inputs"]["captures"] == before["inputs"]["captures"]
    assert after["inputs"]["manifest_digest"] != before["inputs"]["manifest_digest"]
    assert [(r["assertion_reference"], r["coordinate"], r["status"]) for r in after["receipts"]] == [
        (r["assertion_reference"], r["coordinate"], r["status"]) for r in before["receipts"]
    ]
    project.accept(first)
    assert project.report()["comparison"] == before
    assert project.manifest(first) == archived
