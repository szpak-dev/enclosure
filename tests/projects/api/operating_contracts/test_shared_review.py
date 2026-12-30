from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from django.db import connections
from django.test import Client

from tests.guidance_reviews import approve_guidance, previewed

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


def test_pinned_publication_is_local_until_another_project_binds_the_contract(
    client: Client,
    admin_client: Client,
    dependencies: dict[str, str],
    tmp_path: Path,
) -> None:
    record = dependencies["record_id"]
    projects = []
    for name in ("example-first", "example-second"):
        root = tmp_path / name
        root.mkdir()
        python_project(root)
        registered = client.post("/api/projects", registration(discover(client, root), dependencies), content_type=JSON)
        assert registered.status_code == 201
        projects.append(registered.json()["project"]["id"])

    first, second = projects
    own = f"/api/projects/{first}/operating-contract-binding"
    other = f"/api/projects/{second}/operating-contract-binding"
    original = client.get(other).json()
    contract_id = client.get(own).json()["contract"]["id"]
    contract = f"/api/projects/operating-contracts/{contract_id}"
    guidance = {"record_ids": [record]}
    assert client.post(contract + "/revision-preview", guidance, content_type=JSON).json()["requires_approval"]
    binding = {"contract_id": contract_id, "version": 1, "update_policy": "pinned"}
    assert (
        client.put(own, previewed(client, own + "-preview", binding, admin_client), content_type=JSON).status_code
        == 200
    )
    for project in projects:
        scope = client.put(f"/api/projects/{project}/guidance-scopes", guidance, content_type=JSON)
        assert scope.status_code == 200

    preview = client.post(contract + "/revision-preview", guidance, content_type=JSON).json()
    assert preview["requires_approval"] is False
    assert [row["id"] for row in preview["impact"]["projects"]] == [first]
    assert [row["project_id"] for row in preview["impact"]["scopes"]] == [first]
    assert [row["contract_id"] for row in preview["impact"]["revisions"]] == [contract_id]
    published = client.post(contract + "/revisions", {**guidance, "receipt": preview["receipt"]}, content_type=JSON)
    assert published.status_code == 201
    next_binding = {**binding, "version": published.json()["version"]}
    activated = client.put(own, previewed(client, own + "-preview", next_binding), content_type=JSON)
    assert activated.status_code == 200
    assert client.get(other).json() == original

    pending = previewed(client, contract + "/revision-preview", guidance)
    assert (
        client.put(other, previewed(client, other + "-preview", binding, admin_client), content_type=JSON).status_code
        == 200
    )
    assert client.post(contract + "/revisions", pending, content_type=JSON).status_code == 409
    shared = client.post(contract + "/revision-preview", guidance, content_type=JSON).json()
    assert shared["requires_approval"] is True
    assert {row["id"] for row in shared["impact"]["projects"]} == {first, second}

    following = {**binding, "update_policy": "follow-latest"}
    preview = client.post(other + "-preview", following, content_type=JSON).json()
    proposal = preview["change"]["proposed_bindings"][0]
    assert proposal["bound_revision"] == 1
    assert proposal["effective_revision"]["version"] == 2
    assert "Effective revision 2." in preview["change"]["differences"]
    assert shared["change"]["references"] == published.json()["references"]
    assert "Saved version 1" in shared["change"]["differences"][1]
    approve_guidance(admin_client, preview["receipt"])
    applied = client.put(other, {**following, "receipt": preview["receipt"]}, content_type=JSON).json()
    assert applied["effective_revision"]["version"] == proposal["effective_revision"]["version"]


@pytest.mark.django_db(transaction=True)
def test_registration_cannot_start_with_a_stale_record(
    client: Client, dependencies: dict[str, str], tmp_path: Path
) -> None:
    root = tmp_path / "example-race"
    root.mkdir()
    python_project(root)
    project = registration(discover(client, root), dependencies)
    url = "/api/records/" + dependencies["record_id"]
    saved = client.get(url).json()
    draft = previewed(
        client,
        url + "/update-preview",
        {
            "title": "Example revised",
            "content": saved["content"],
            "expected_revision": saved["revision"],
            "category_id": dependencies["category_id"],
            "tag_ids": [dependencies["tag_id"]],
            "resources": [],
        },
    )
    barrier = Barrier(2)

    def compete(register: bool) -> int:
        try:
            barrier.wait(timeout=10)
            if register:
                return Client().post("/api/projects", project, content_type=JSON).status_code
            return Client().put(url, draft, content_type=JSON).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        registered, edited = workers.map(compete, [True, False])
    assert registered == 201
    assert edited in {200, 409}
    result = client.post("/api/projects/workspace-contexts", {"root": str(root), "task": "Example"}, content_type=JSON)
    assert result.json()["readiness"] == "ready"
    assert result.json()["guidance"][0]["title"] == client.get(url).json()["title"]
