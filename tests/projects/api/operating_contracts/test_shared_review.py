from pathlib import Path

import pytest
from django.test import Client

from tests.guidance_reviews import approve_guidance

from ..support import discover, python_project, registration

pytestmark = pytest.mark.django_db
JSON = "application/json"


def test_project_budget_recovery_keeps_others_guidance_and_invalidates_changed_scope(
    client: Client,
    admin_client: Client,
    dependencies: dict[str, str],
    tmp_path: Path,
) -> None:
    roots = [tmp_path / "example-first", tmp_path / "example-second"]
    record = dependencies["record_id"]
    project_ids = []
    for root in roots:
        root.mkdir()
        python_project(root)
        registered = client.post("/api/projects", registration(discover(client, root), dependencies), content_type=JSON)
        assert registered.status_code == 201
        project_ids.append(registered.json()["project"]["id"])

    def context(root: Path) -> dict:
        return client.post(
            "/api/projects/workspace-contexts", {"root": str(root), "task": "Example budget"}, content_type=JSON
        ).json()

    before = context(roots[1])
    assert before["readiness"] == "ready"
    url = f"/api/records/{record}"
    saved = client.get(url).json()
    draft = {
        "title": "Example reduced",
        "content": {},
        "category_id": dependencies["category_id"],
        "tag_ids": [dependencies["tag_id"]],
        "resources": [],
        "expected_revision": saved["revision"],
    }
    preview = client.post(url + "/update-preview", draft, content_type=JSON).json()
    assert preview["requires_approval"]
    assert {row["id"] for row in preview["impact"]["projects"]} == set(project_ids)
    assert len(preview["impact"]["bindings"]) == 2
    assert len(preview["impact"]["revisions"]) == 2
    receipt = preview["receipt"]
    save = {**draft, "receipt": receipt}
    denied = client.put(url, save, content_type=JSON)
    assert denied.status_code == 409
    assert denied.json()["reason_code"] == "shared_authority_approval_required"
    assert client.post(f"/api/security/approval-requests/{receipt}/approvals").status_code == 409
    review = f"/api/security/approval-requests/guidance-reviews/{receipt}"
    decision = admin_client.get(review).json()
    assert (
        client.post(review + "/approve", {"scope_digest": decision["scope_digest"]}, content_type=JSON).status_code
        == 409
    )
    assert admin_client.post(review + "/approve", {"scope_digest": "0" * 64}, content_type=JSON).status_code == 409
    approve_guidance(admin_client, receipt)
    scopes = f"/api/projects/{project_ids[0]}/guidance-scopes"
    assert client.put(scopes, {"record_ids": [record]}, content_type=JSON).status_code == 200
    assert client.put(url, save, content_type=JSON).status_code == 409
    assert client.get(url).json() == saved
    optional = client.post(
        "/api/records",
        {
            "title": "Example supplemental",
            "category_id": dependencies["category_id"],
            "tag_ids": [dependencies["tag_id"]],
            "content": {"summary": "x" * 5000, "applies_when": ["example budget"], "guidance": ["Example guidance"]},
            "resources": [],
        },
        content_type=JSON,
    ).json()
    assert client.put(scopes, {"record_ids": [optional["id"]]}, content_type=JSON).status_code == 200
    omitted = context(roots[0])["receipt"]["omissions"]
    assert omitted[0]["code"] == "optional-budget-exhausted"
    assert "bounded reads" in omitted[0]["message"]
    assert client.put(scopes, {"record_ids": []}, content_type=JSON).status_code == 200
    assert context(roots[0])["receipt"]["omissions"] == []
    after = context(roots[1])
    assert after["guidance"] == before["guidance"]
    assert after["receipt"]["items"] == before["receipt"]["items"]
    assert client.get(url).json() == saved
