import pytest
from django.core.management import call_command

from ...fixtures import Project, Source
from ...migration_fixture import MigrationTarget


# Schema changes must run outside the explorer module's shared project transaction.
@pytest.mark.django_db(transaction=True)
@pytest.mark.health
def test_saved_check_keeps_exact_verified_references_across_upgrade(fresh_project: Project) -> None:
    project = fresh_project
    project.activate()
    project.source(Source.PROPERTY_INTEGER)
    report = project.report()
    expected = []
    receipts = report["comparison"]["receipts"]
    for row in receipts:
        reference = row["assertion_reference"]
        if row["status"] == "verified" and reference not in expected:
            expected.append(reference)
    assert expected and any(row["status"] == "mismatched" for row in receipts)
    path = project.health_url().removesuffix("health-violations") + "conformance-result/latest"
    saved = project.api.get(path)["completed"]
    assert saved["revision"] == report["revision"]
    assert saved["verified"] == expected
    outline_url = f"/api/projects/{project.resolution['project']['id']}/conformance-outline"
    outline = project.api.get(outline_url)
    call_command("migrate", "projects", MigrationTarget.BEFORE_CONFORMANCE_OUTLINE, verbosity=0, interactive=False)
    call_command("migrate", "projects", verbosity=0, interactive=False)
    assert project.api.get(path)["completed"] == saved
    assert project.api.get(outline_url) == outline
