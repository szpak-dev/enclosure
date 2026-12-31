import json
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from threading import Barrier, Event

import pytest
from django.core.management import call_command
from django.db import connections, transaction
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
    optional = client.post(
        "/api/records",
        {
            "title": "Shared operating guidance",
            "category_id": dependencies["category_id"],
            "tag_ids": [dependencies["tag_id"]],
            "content": {"summary": "x" * 5000, "applies_when": ["example budget"], "guidance": ["Example guidance"]},
            "resources": [{"language": "python", "path": "example.py", "content": "example = True\n"}],
        },
        content_type=JSON,
    ).json()
    source = f"/api/records/{optional['id']}"
    original = client.get(source).json()
    versions = client.get(source + "/versions").json()
    snapshot = client.get(source + "/versions/1", {"limit": 8000}).json()
    assert not snapshot["has_more"]
    project_ids = []
    for root in roots:
        root.mkdir()
        python_project(root)
        request = registration(discover(client, root), dependencies)
        if root == roots[1]:
            request["record_ids"].append(optional["id"])
        registered = client.post("/api/projects", request, content_type=JSON)
        assert registered.status_code == 201
        project_ids.append(registered.json()["project"]["id"])

    def context(root: Path) -> dict:
        return client.post(
            "/api/projects/workspace-contexts", {"root": str(root), "task": "Example budget"}, content_type=JSON
        ).json()

    before = context(roots[1])
    assert before["readiness"] == "ready"
    assert optional["id"] in {row["id"] for row in before["guidance"]}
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
    assert client.post(f"/api/security/approval-requests/{receipt}/approvals").status_code == 401
    assert admin_client.post(f"/api/security/approval-requests/{receipt}/approvals").status_code == 409
    review = f"/api/security/approval-requests/guidance-reviews/{receipt}"
    decision = admin_client.get(review).json()
    assert (
        client.post(review + "/approve", {"scope_digest": decision["scope_digest"]}, content_type=JSON).status_code
        == 401
    )
    assert admin_client.post(review + "/approve", {"scope_digest": "0" * 64}, content_type=JSON).status_code == 409
    approve_guidance(admin_client, receipt)
    scopes = f"/api/projects/{project_ids[0]}/guidance-scopes"
    assert client.put(scopes, {"record_ids": [record]}, content_type=JSON).status_code == 200
    assert client.put(url, save, content_type=JSON).status_code == 409
    assert client.get(url).json() == saved
    assert client.put(scopes, {"record_ids": [optional["id"]]}, content_type=JSON).status_code == 200
    omitted = context(roots[0])["receipt"]["omissions"]
    assert omitted[0]["code"] == "optional-budget-exhausted"
    assert omitted[0]["guidance_ids"] == [optional["id"]]
    assert "bounded reads" in omitted[0]["message"]
    assert client.put(scopes, {"record_ids": []}, content_type=JSON).status_code == 200
    assert context(roots[0])["receipt"]["omissions"] == []
    after = context(roots[1])
    assert client.get(source).json() == original
    assert client.get(source + "/versions").json() == versions
    assert client.get(source + "/versions/1", {"limit": 8000}).json() == snapshot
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
        root = tmp_path / name / "service"
        root.mkdir(parents=True)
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
    rebind = client.post(other + "-preview", binding, content_type=JSON).json()
    contracts = rebind["impact"]["contracts"]
    assert set(contracts) == {original["contract"]["id"], contract_id}
    assert len({item["label"] for item in contracts.values()}) == 1
    assert rebind["change"]["proposed_bindings"][0]["contract"]["id"] == contract_id
    for key, source in contracts.items():
        link = client.get(source["href"].removeprefix("#"), HTTP_ACCEPT="application/vnd.siren+json")
        assert link.json()["properties"]["id"] == key
    approve_guidance(admin_client, rebind["receipt"])
    assert client.put(other, {**binding, "receipt": rebind["receipt"]}, content_type=JSON).status_code == 200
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

    policies = [
        {"kind": "policy", "id": name, "authority": f"example:{name}", "revision": "3"}
        for name in ("quality", "release")
    ]
    policies.append({**policies[0], "id": "second-quality-policy"})
    update = {**guidance, "references": policies}
    preview = client.post(contract + "/revision-preview", update, content_type=JSON).json()
    assert preview["requires_approval"]
    affected = {item["id"]: item for item in preview["impact"]["projects"]}
    assert {row["title"] for row in affected.values()} == {"service"}
    assert len({row["href"] for row in affected.values()}) == 2
    for key, name in zip(projects, ("example-first", "example-second"), strict=True):
        assert affected[key]["workspaces"] == [str(tmp_path / name / "service")]
        assert (
            client.get(affected[key]["href"].removeprefix("#"), HTTP_ACCEPT="application/vnd.siren+json").json()[
                "properties"
            ]["id"]
            == key
        )
    assert any("Pinned" in line for line in affected[first]["effects"])
    assert any("→ revision 3" in line for line in affected[second]["effects"])
    change = preview["change"]
    assert change["previous_references"] == published.json()["references"]
    assert change["references"][1:] == policies
    for position, policy in enumerate(policies, start=2):
        assert any(
            policy["authority"] in line and f"Proposed reference {position}" in line for line in change["differences"]
        )
    body = {**update, "receipt": preview["receipt"]}
    before = client.get(own).json()
    assert client.post(contract + "/revisions", body, content_type=JSON).status_code == 409
    assert client.get(own).json() == before
    assert client.get(other).json() == applied
    approve_guidance(admin_client, preview["receipt"])
    result = client.post(contract + "/revisions", body, content_type=JSON)
    assert result.status_code == 201
    assert result.json()["version"] == 3
    assert client.get(own).json() == before
    assert client.get(other).json()["effective_revision"] == result.json()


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


def bind_replacement(client: Client, admin_client: Client, project: str, record_id: str) -> None:
    binding = f"/api/projects/{project}/operating-contract-binding"
    contract_id = client.get(binding).json()["contract"]["id"]
    contract = f"/api/projects/operating-contracts/{contract_id}"
    proposal = {"record_ids": [record_id]}
    preview = previewed(client, contract + "/revision-preview", proposal, admin_client)
    publication = client.post(contract + "/revisions", preview, content_type=JSON)
    assert publication.status_code == 201, publication.content
    change = {"contract_id": contract_id, "version": publication.json()["version"], "update_policy": "pinned"}
    result = client.put(binding, previewed(client, binding + "-preview", change, admin_client), content_type=JSON)
    assert result.status_code == 200, result.content


def test_malformed_guidance_cannot_enter_scopes_and_a_bound_source_can_be_replaced(
    client: Client, admin_client: Client, dependencies: dict[str, str], tmp_path: Path
) -> None:
    python_project(tmp_path)
    registered = client.post("/api/projects", registration(discover(client, tmp_path), dependencies), content_type=JSON)
    project = registered.json()["project"]["id"]
    url = f"/api/records/{dependencies['record_id']}"
    draft = {
        "title": "Project context",
        "category_id": dependencies["category_id"],
        "content": {"guidance": "not a list"},
        "tag_ids": [dependencies["tag_id"]],
        "resources": [],
    }
    revision = previewed(client, url + "/update-preview", {**draft, "expected_revision": 1}, admin_client)
    response = client.put(url, revision, content_type=JSON)
    assert response.status_code == 200, response.content
    scope = f"/api/projects/{project}/guidance-scopes"
    assert client.put(scope, {"record_ids": [dependencies["record_id"]]}, content_type=JSON).status_code == 422
    assert client.get(scope).json()["items"] == []
    request = {"root": str(tmp_path), "task": "Example"}
    context = client.post("/api/projects/workspace-contexts", request, content_type=JSON).json()
    assert context["readiness"] == "incomplete"
    assert context["guidance"] == []
    assert "mandatory_guidance_unavailable" in {item["code"] for item in context["receipt"]["diagnostics"]}
    replacement = client.post("/api/records", {**draft, "content": {"guidance": ["Valid"]}}, content_type=JSON)
    bind_replacement(client, admin_client, project, replacement.json()["id"])
    context = client.post("/api/projects/workspace-contexts", request, content_type=JSON).json()
    assert context["readiness"] == "ready"
    assert context["guidance"][0]["guidance"] == ["Valid"]
    assert client.get(url).json() == response.json()


def test_detaching_supplemental_guidance_cannot_remove_authority(
    client: Client, dependencies: dict[str, str], tmp_path: Path
) -> None:
    draft = {
        "title": "Example optional",
        "category_id": dependencies["category_id"],
        "tag_ids": [dependencies["tag_id"]],
        "content": {"guidance": ["Keep this rule"]},
        "resources": [],
    }
    saved = client.post("/api/records", draft, content_type=JSON).json()
    projects = []
    for name in ("example-first", "example-second"):
        root = tmp_path / name
        root.mkdir()
        python_project(root)
        result = client.post("/api/projects", registration(discover(client, root), dependencies), content_type=JSON)
        projects.append(result.json()["project"]["id"])
    routes = [f"/api/projects/{key}/guidance-scopes" for key in projects]
    for ids in ([saved["id"]], []):
        for route in routes:
            assert client.put(route, {"record_ids": ids}, content_type=JSON).status_code == 200
    url = f"/api/records/{saved['id']}"
    replacement = {**draft, "content": {}, "expected_revision": saved["revision"]}
    preview = client.post(url + "/update-preview", replacement, content_type=JSON).json()
    assert preview["requires_approval"]
    assert {row["id"] for row in preview["impact"]["projects"]} == set(projects)
    assert not preview["impact"]["scopes"]
    denied = client.put(url, {**replacement, "receipt": preview["receipt"]}, content_type=JSON)
    assert denied.status_code == 409
    for route in routes:
        assert client.put(route, {"record_ids": [saved["id"]]}, content_type=JSON).status_code == 200
    assert client.get(url).json() == saved


def test_same_title_publication_names_removed_and_added_sources(
    client: Client, dependencies: dict[str, str], tmp_path: Path
) -> None:
    python_project(tmp_path)
    registered = client.post("/api/projects", registration(discover(client, tmp_path), dependencies), content_type=JSON)
    project = registered.json()["project"]["id"]
    binding = client.get(f"/api/projects/{project}/operating-contract-binding").json()
    contract = binding["contract"]["id"]
    old = client.get(f"/api/records/{dependencies['record_id']}").json()
    new = client.post(
        "/api/records",
        {
            "title": old["title"],
            "category_id": dependencies["category_id"],
            "tag_ids": [dependencies["tag_id"]],
            "resources": [],
            "content": {"guidance": ["Different rule"]},
        },
        content_type=JSON,
    ).json()
    preview = client.post(
        f"/api/projects/operating-contracts/{contract}/revision-preview", {"record_ids": [new["id"]]}, content_type=JSON
    ).json()
    removed, added = preview["change"]["sources"]
    assert removed["label"].startswith("Remove " + old["title"])
    assert added["label"].startswith("Add " + new["title"])
    client.defaults["HTTP_ACCEPT"] = "application/vnd.siren+json"
    for link, record in ((removed, old), (added, new)):
        assert client.get(link["href"].removeprefix("#")).json()["properties"]["id"] == record["id"]
    review = client.get(preview["browser"].removeprefix("#")).json()
    assert review["properties"]["change"] == preview["change"]
    assert "guidance-review" in review["class"]
    assert "approve_guidance_review" in {action["name"] for action in review["actions"]}


def test_supplemental_budget_only_counts_public_guidance(
    client: Client, dependencies: dict[str, str], tmp_path: Path
) -> None:
    python_project(tmp_path)
    registered = client.post("/api/projects", registration(discover(client, tmp_path), dependencies), content_type=JSON)
    project = registered.json()["project"]["id"]
    payload = {
        "title": "Example supplemental",
        "category_id": dependencies["category_id"],
        "tag_ids": [dependencies["tag_id"]],
        "resources": [],
        "content": {"summary": "Sample"},
    }
    optional = client.post("/api/records", payload, content_type=JSON).json()
    scopes = f"/api/projects/{project}/guidance-scopes"
    assert client.put(scopes, {"record_ids": [optional["id"]]}, content_type=JSON).status_code == 200
    context = client.post(
        "/api/projects/workspace-contexts", {"root": str(tmp_path), "task": "Example"}, content_type=JSON
    ).json()
    guidance = next(row for row in context["guidance"] if row["id"] == optional["id"])
    assert "record_version" not in guidance
    assert context["receipt"]["budget"]["used_optional_characters"] == len(
        json.dumps(guidance, ensure_ascii=False, separators=(",", ":"))
    )


def test_schema_review_requires_the_exact_schema_and_project_audience(
    client: Client, admin_client: Client, dependencies: dict[str, str], tmp_path: Path
) -> None:
    category = f"/api/records/categories/{dependencies['category_id']}"
    url = category + "/content-schema"
    payload = {"content_schema": {"type": "object", "required": ["example"]}}
    before = client.get(category).json()
    projects = set()
    for name in ("first", "second"):
        root = tmp_path / name
        root.mkdir()
        python_project(root)
        registered = client.post("/api/projects", registration(discover(client, root), dependencies), content_type=JSON)
        assert registered.status_code == 201
        projects.add(registered.json()["project"]["id"])
        blocked = client.put(url, payload, content_type=JSON)
        assert blocked.status_code == 409, blocked.content
        assert blocked.json()["reason_code"] == "shared_authority_approval_required"
        receipt = blocked.json()["approval_request_id"]
        review = admin_client.get(f"/api/security/approval-requests/guidance-reviews/{receipt}").json()
        assert blocked.json()["browser"] == review["browser"]
        assert {project["id"] for project in review["impact"]["projects"]} == projects
        assert any("stale" in line for line in review["change"]["differences"])
        assert any("example" in line for line in review["change"]["differences"])
        assert review["change"]["sources"]
        assert client.get(category).json() == before
        approve_guidance(admin_client, receipt)
    altered = client.put(url, {"content_schema": {"type": "object"}}, content_type=JSON)
    assert altered.status_code == 409
    assert client.get(category).json() == before
    for name in ("first", "second"):
        context = client.post(
            "/api/projects/workspace-contexts", {"root": str(tmp_path / name), "task": "Example"}, content_type=JSON
        ).json()
        assert context["readiness"] == "ready"
    assert client.put(url, payload, content_type=JSON).json()["version"] == 2
    assert client.put(url, payload, content_type=JSON).status_code == 409
    assert client.get(category).json()["schema_version"] == 2

    first, second = (tmp_path / name for name in ("first", "second"))
    request = {"root": str(first), "task": "Example"}
    context_url = "/api/projects/workspace-contexts"
    stale = client.post(context_url, request, content_type=JSON).json()
    assert stale["readiness"] == "incomplete"
    original_url = f"/api/records/{dependencies['record_id']}"
    original = client.get(original_url).json()
    replacement = client.post(
        "/api/records",
        {
            "title": original["title"],
            "category_id": dependencies["category_id"],
            "tag_ids": [dependencies["tag_id"]],
            "content": {"example": "New mandatory field"},
            "resources": [],
        },
        content_type=JSON,
    ).json()
    assert replacement["schema_version"] == 2
    bind_replacement(client, admin_client, stale["project_id"], replacement["id"])
    assert client.post(context_url, request, content_type=JSON).json()["readiness"] == "ready"
    other = client.post(context_url, {**request, "root": str(second)}, content_type=JSON).json()
    assert other["readiness"] == "incomplete"
    assert other["guidance"][0]["id"] == dependencies["record_id"]
    assert client.get(original_url).json() == original


@pytest.mark.django_db(transaction=True)
def test_upgrade_recovers_removed_routes_and_protects_unknown_history(
    client: Client, dependencies: dict[str, str], tmp_path: Path
) -> None:
    python_project(tmp_path)
    registered = client.post("/api/projects", registration(discover(client, tmp_path), dependencies), content_type=JSON)
    project = registered.json()["project"]["id"]
    route = f"/api/projects/{project}/guidance-scopes"
    category = client.post(
        "/api/records/categories",
        {"title": "Example optional", "content_schema": {"type": "object"}},
        content_type=JSON,
    ).json()
    draft = {
        "title": "Example",
        "category_id": category["id"],
        "tag_ids": [dependencies["tag_id"]],
        "content": {},
        "resources": [],
    }

    def create(title: str) -> str:
        created = client.post("/api/records", {**draft, "title": title}, content_type=JSON)
        assert created.status_code == 201
        return created.json()["id"]

    def preview(key: str) -> dict:
        response = client.post(
            f"/api/records/{key}/update-preview", {**draft, "expected_revision": 1}, content_type=JSON
        )
        assert response.status_code == 200, response.content
        return response.json()

    known = create("Example with a review")
    unknown = create("Example without a review")
    assert client.put(route, {"record_ids": [known, unknown]}, content_type=JSON).status_code == 200
    assert preview(known)["requires_approval"]
    assert client.put(route, {"record_ids": []}, content_type=JSON).status_code == 200
    call_command("migrate", "projects", "0014", verbosity=0, interactive=False)
    call_command("migrate", "projects", verbosity=0, interactive=False)
    missing = preview(unknown)
    assert missing["impact"]["incomplete_history"] and missing["requires_approval"]
    assert not missing["impact"]["projects"]
    blocked = client.put(
        f"/api/records/{unknown}",
        {**draft, "expected_revision": 1, "receipt": missing["receipt"]},
        content_type=JSON,
    )
    assert blocked.status_code == 409
    recovered = preview(known)
    assert recovered["requires_approval"]
    assert [item["id"] for item in recovered["impact"]["projects"]] == [project]
    assert not recovered["impact"]["scopes"]
    assert (
        client.put(
            f"/api/records/categories/{category['id']}/content-schema",
            {"content_schema": {"type": "object"}},
            content_type=JSON,
        ).status_code
        == 409
    )
    current = preview(create("Example after upgrade"))
    assert not current["requires_approval"]
    assert not current["impact"]["incomplete_history"]


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("route", ["guidance-scopes", "guidance-relationships"])
def test_concurrent_assignment_revalidates_committed_guidance(
    client: Client, dependencies: dict[str, str], tmp_path: Path, route: str
) -> None:
    python_project(tmp_path)
    registered = client.post("/api/projects", registration(discover(client, tmp_path), dependencies), content_type=JSON)
    assert registered.status_code == 201
    url = f"/api/projects/{registered.json()['project']['id']}/{route}"
    draft = {
        "title": "Example supplemental",
        "category_id": dependencies["category_id"],
        "tag_ids": [dependencies["tag_id"]],
        "resources": [],
        "content": {"guidance": ["Valid"]},
    }
    created = client.post("/api/records", draft, content_type=JSON)
    assert created.status_code == 201
    key = created.json()["id"]
    source = f"/api/records/{key}"
    data = previewed(
        client, source + "/update-preview", {**draft, "expected_revision": 1, "content": {"guidance": "malformed"}}
    )
    payload = (
        {"record_ids": [key]}
        if route == "guidance-scopes"
        else {
            "relationships": [
                {"source_record_id": key, "target_record_id": dependencies["record_id"], "kind": "containment"}
            ]
        }
    )
    started = Event()

    def assign() -> int:
        try:
            other = Client()
            started.set()
            return other.put(url, payload, content_type=JSON).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as pool:
        with transaction.atomic():
            assert client.put(source, data, content_type=JSON).status_code == 200
            other = pool.submit(assign)
            assert started.wait(timeout=10)
            # Keep the save uncommitted while a second request tries to attach the previous version.
            wait([other], timeout=1)
        assert other.result(timeout=10) == 422
    assert client.get(url).json()["items"] == []
