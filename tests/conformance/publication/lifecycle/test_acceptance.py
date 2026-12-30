from http import HTTPStatus
from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Factory, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_acceptance_and_rollback(project: Project, factory: Factory) -> None:
    accepted = project.activate()
    before = project.report()
    before_manifest = project.manifest(accepted)
    outline = f"/api/projects/{project.resolution['project']['id']}/conformance-outline"
    original = project.api.get(outline)
    assert original["publication_id"] == accepted["id"]
    assert original["manifest_digest"] == before_manifest["digest"]
    tree = project.authoring.tree("service.py")
    classes = project.authoring.classes(Document.INTEGER_CLASS)
    replacement = factory.unit(project.authoring, tree, classes, factory.scope(Language.PYTHON))
    published = project.publish([replacement])
    assert published["version"] == accepted["version"] + 1
    assert project.report() == before
    assert project.api.get(outline) == original
    project.accept(published)
    changed = project.report()
    updated = project.api.get(outline)
    assert updated["publication_id"] == published["id"]
    assert updated["manifest_digest"] == changed["comparison"]["inputs"]["manifest_digest"]
    assert changed["comparison"]["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert changed["comparison"]["failed_count"] == 1
    assert changed["comparison"]["inputs"]["captures"] == before["comparison"]["inputs"]["captures"]
    assert changed["comparison"]["inputs"]["manifest_digest"] != before["comparison"]["inputs"]["manifest_digest"]
    project.accept(accepted)
    recovered = project.report()
    assert recovered["comparison"] == before["comparison"]
    assert project.api.get(outline) == original
    assert project.manifest(accepted) == before_manifest


@pytest.mark.parametrize(
    "attack", ("missing", "authority", "revision", "multiple", "foreign", "foreign_local_authority")
)
def test_invalid_acceptance_cannot_reuse_healthy_result(
    project: Project, factory: Factory, attack: str, tmp_path: Path
) -> None:
    accepted = project.activate()
    before = project.report()
    target = accepted
    if attack in {"foreign", "foreign_local_authority"}:
        root = tmp_path / "example-foreign"
        project.documents.install(root, Language.PYTHON, Source.BASELINE)
        current = project.api.get(f"/api/projects/{project.resolution['project']['id']}")
        binding = project.api.get(f"/api/projects/{project.resolution['project']['id']}/operating-contract-binding")
        foreign = project.api.post(
            "/api/projects",
            {
                "discovery": {
                    "root": str(root),
                    "stack": {"language": "python", "language_version": "", "package_manager": "example"},
                },
                "architecture_root": str(root),
                "boundaries_yaml": "excluded_patterns: []",
                "shape_yaml": "shape: {realms: [{name: example, match: '*', shape: {}}]}",
                "scaffolding_id": current["scaffolding_id"],
                "record_ids": [
                    item["id"] for item in binding["effective_revision"]["references"] if item["kind"] == "guidance"
                ],
            },
        )
        target = project.api.post(
            f"/api/projects/{foreign['project']['id']}/architecture-contract-publications",
            project.publication_body([project.unit]),
        )
    reference = {
        "kind": "architecture",
        "id": target["id"],
        "authority": target["authority"],
        "revision": target["revision"],
    }
    if attack == "foreign_local_authority":
        reference["authority"] = accepted["authority"]
    elif attack == "missing":
        reference["id"] = "example-missing"
    elif attack == "authority":
        reference["authority"] = "example-wrong"
    elif attack == "revision":
        reference["revision"] = "example-wrong"
    references = [reference]
    if attack == "multiple":
        another = project.publish([{**project.unit, "key": "example-second"}])
        references.append(
            {
                "kind": "architecture",
                "id": another["id"],
                "authority": another["authority"],
                "revision": another["revision"],
            }
        )
    project.accept_references(references)
    rejected = project.api.get(project.health_url(), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert rejected["detail"]
    outline = f"/api/projects/{project.resolution['project']['id']}/conformance-outline"
    if attack in {"authority", "foreign"}:
        assert project.api.get(outline)["assertions"] == []
    else:
        assert project.api.get(outline, HTTPStatus.UNPROCESSABLE_ENTITY)["detail"]
    project.accept(accepted)
    assert project.report()["comparison"] == before["comparison"]


def test_archive_keeps_its_pinned_model(project: Project) -> None:
    accepted = project.activate()
    manifest = project.manifest(accepted)
    before = project.report()
    context = project.authoring.context()
    model = project.api.post("/api/diagrams/universal-models", project.documents.read(Document.LARGE_MODEL))
    replacement = project.api.put(
        f"/api/diagram-sets/{project.authoring.diagram_set_id}/authoring-model",
        {
            "expected_context_revision": context["revision"],
            "model_revision": model["revision"],
            "bindings": context["bindings"],
        },
    )
    assert replacement["model"] == model
    assert project.manifest(accepted) == manifest
    assert project.report()["comparison"] == before["comparison"]
    assert project.api.get(f"{project.publications_url()}/{accepted['id']}") == accepted
