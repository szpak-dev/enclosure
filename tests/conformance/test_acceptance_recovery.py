import pytest

from .fixtures import Conclusion, Document, Factory, Language, Project

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_publication_takes_effect_only_after_acceptance_and_old_acceptance_can_be_restored(
    project: Project, factory: Factory
) -> None:
    accepted = project.activate()
    before = project.report()
    before_manifest = project.manifest(accepted)
    tree = project.authoring.tree("service.py")
    classes = project.authoring.classes(Document.INTEGER_CLASS)
    replacement = factory.unit(project.authoring, tree, classes, factory.scope(Language.PYTHON))
    published = project.publish([replacement])
    assert published["version"] == accepted["version"] + 1
    assert project.report() == before
    project.accept(published)
    changed = project.report()
    assert changed["comparison"]["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert changed["comparison"]["failed_count"] == 1
    assert changed["comparison"]["inputs"]["captures"] == before["comparison"]["inputs"]["captures"]
    assert changed["comparison"]["inputs"]["manifest_digest"] != before["comparison"]["inputs"]["manifest_digest"]
    project.accept(accepted)
    recovered = project.report()
    assert recovered["comparison"] == before["comparison"]
    assert project.manifest(accepted) == before_manifest
