import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.core.management import call_command
from django.db import connections
from django.test import Client

from tests.guidance_reviews import previewed

pytestmark = pytest.mark.django_db
JSON = "application/json"


@pytest.fixture
def example(client: Client) -> tuple[str, dict]:
    category = client.post(
        "/api/records/categories",
        {"title": "Example", "content_schema": {"type": "object"}},
        content_type=JSON,
    ).json()
    tag = client.post("/api/records/tags", {"name": "example"}, content_type=JSON).json()
    payload = {
        "category_id": category["id"],
        "tag_ids": [tag["id"]],
        "title": "Example",
        "content": {"example": {"nested": [None, False, 0, "🌍"]}},
        "resources": [{"language": "python", "path": "example.py", "content": "example = 1\r\n"}],
    }
    created = client.post("/api/records", payload, content_type=JSON)
    assert created.status_code == 201
    return f"/api/records/{created.json()['id']}", {**payload, "expected_revision": created.json()["revision"]}


def reviewed(client: Client, url: str, payload: dict) -> dict:
    response = client.post(url + "/update-preview", payload, content_type=JSON)
    assert response.status_code == 200, response.content
    return {**payload, "receipt": response.json()["receipt"]}


@pytest.mark.parametrize(
    "source",
    ['{"example":0.1234567890123456789}', '{"example":1e-500}', '{"example":-0}', '{"example":{"key":1,"key":2}}'],
)
def test_unrepresentable_json_cannot_enter_history(client: Client, example: tuple[str, dict], source: str) -> None:
    url, payload = example
    draft = json.dumps({**payload, "content": "example-source"}).replace('"example-source"', source)
    assert client.post(url + "/update-preview", draft, content_type=JSON).status_code == 422
    assert client.get(url).json()["revision"] == 1


def test_reused_label_cannot_hide_a_tag_replacement(client: Client, example: tuple[str, dict]) -> None:
    url, payload = example
    tags = "/api/records/tags"
    renamed = client.put(tags + "/" + payload["tag_ids"][0], {"name": "example renamed"}, content_type=JSON)
    assert renamed.status_code == 200
    other = client.post(tags, {"name": "example"}, content_type=JSON).json()
    draft = {**payload, "tag_ids": [other["id"]]}
    preview = client.post(url + "/update-preview", draft, content_type=JSON).json()
    changes = "\n".join(preview["change"]["differences"])
    assert "removed_tags" in changes and "added_tags" in changes
    assert other["id"] not in changes


def test_consumed_review_cannot_be_rejected_after_save(
    client: Client, admin_client: Client, example: tuple[str, dict]
) -> None:
    url, payload = example
    draft = reviewed(client, url, payload)
    assert client.put(url, draft, content_type=JSON).status_code == 200
    approval = "/api/security/approval-requests/" + draft["receipt"]
    assert client.get(approval).json()["state"] == "consumed"
    assert admin_client.post(approval + "/rejections").status_code == 404


def test_restore_after_moving_last_record_preserves_historical_schema(
    client: Client, example: tuple[str, dict]
) -> None:
    url, payload = example
    categories = "/api/records/categories"
    other = client.post(
        categories, {"title": "Example other", "content_schema": {"type": "object"}}, content_type=JSON
    ).json()
    draft = reviewed(client, url, {**payload, "category_id": other["id"]})
    assert client.put(url, draft, content_type=JSON).status_code == 200
    schema = categories + "/" + payload["category_id"] + "/content-schema"
    updated = client.put(schema, {"content_schema": {"type": "object", "required": ["example-new"]}}, content_type=JSON)
    assert updated.json()["version"] == 2
    version = url + "/versions/1"
    base = {"expected_revision": 2}
    preview = client.post(version + "/restore-preview", base, content_type=JSON).json()
    restored = client.post(version + "/restore", {**base, "receipt": preview["receipt"]}, content_type=JSON).json()
    assert restored["schema_version"] == 1
    assert restored["content"] == payload["content"]
    assert restored["revision"] == 3


def test_missing_attachments_changed_payload_and_unreviewed_save_leave_the_base_intact(
    client: Client,
    example: tuple[str, dict],
) -> None:
    url, payload = example
    missing = dict(payload)
    del missing["resources"]
    assert client.post(url + "/update-preview", missing, content_type=JSON).status_code == 422
    assert client.put(url, payload, content_type=JSON).status_code == 422
    approved = reviewed(client, url, payload)
    assert client.put(url, {**approved, "resources": []}, content_type=JSON).status_code == 409
    assert client.get(url).json()["resource_count"] == 1
    assert len(client.get(url + "/versions").json()["items"]) == 1


@pytest.mark.django_db(transaction=True)
def test_same_base_has_only_one_winner(client: Client, example: tuple[str, dict]) -> None:
    url, payload = example
    drafts = [reviewed(client, url, {**payload, "title": f"Example {index}"}) for index in range(2)]
    barrier = Barrier(2)

    def save(draft: dict) -> tuple[int, dict]:
        try:
            barrier.wait(timeout=10)
            response = Client().put(url, draft, content_type=JSON)
            return response.status_code, response.json()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = sorted(workers.map(save, drafts), key=lambda item: item[0])
    assert [status for status, _ in results] == [200, 409]
    assert results[1][1]["reason_code"] == "record_revision_stale"
    assert client.get(url).json() == results[0][1]
    assert [item["revision"] for item in client.get(url + "/versions").json()["items"]] == [2, 1]


def test_two_edits_keep_complete_history_and_restore_appends(client: Client, example: tuple[str, dict]) -> None:
    url, payload = example
    first = reviewed(client, url, {**payload, "title": "Example revised"})
    assert client.put(url, first, content_type=JSON).status_code == 200
    assert client.put(url, first, content_type=JSON).status_code == 409
    removal = {**payload, "expected_revision": 2, "resources": [], "content": {}}
    preview = client.post(url + "/update-preview", removal, content_type=JSON).json()
    assert "example.py" in "".join(preview["change"]["differences"])
    replacement = client.put(url, {**removal, "receipt": preview["receipt"]}, content_type=JSON)
    assert replacement.status_code == 200
    assert replacement.json()["resource_count"] == 0
    history = client.get(url + "/versions", {"limit": 2}).json()
    assert [row["revision"] for row in history["items"]] == [3, 2]
    assert history["has_more"]
    assert client.get(url + "/versions", {"offset": history["next_offset"]}).json()["items"][0]["revision"] == 1
    version = url + "/versions/2"
    source = ""
    while True:
        page = client.get(version, {"offset": len(source), "limit": 151}).json()
        source += page["content"]
        if not page["has_more"]:
            break
    saved = json.loads(source)
    assert saved["detail"]["content"] == payload["content"]
    assert saved["resources"] == payload["resources"]
    restore = {"expected_revision": 3}
    review = client.post(version + "/restore-preview", restore, content_type=JSON).json()
    response = client.post(version + "/restore", {**restore, "receipt": review["receipt"]}, content_type=JSON)
    assert response.status_code == 200, response.content
    assert response.json()["revision"] == 4
    assert response.json()["title"] == "Example revised"
    assert response.json()["content"] == payload["content"]
    assert response.json()["resources"] == saved["detail"]["resources"]
    assert [row["revision"] for row in client.get(url + "/versions").json()["items"]] == [4, 3, 2, 1]


@pytest.mark.django_db(transaction=True)
def test_tag_deletion_cannot_remove_a_concurrent_assignment(
    admin_client: Client, client: Client, example: tuple[str, dict]
) -> None:
    url, payload = example
    tag = client.post("/api/records/tags", {"name": "example pending"}, content_type=JSON).json()
    path = "/api/records/tags/" + tag["id"]
    proposed = reviewed(client, url, {**payload, "tag_ids": [tag["id"]]})
    request = client.delete(path).json()["approval_request_id"]
    assert admin_client.post(f"/api/security/approval-requests/{request}/approvals").status_code == 200
    barrier = Barrier(2)

    def compete(assign: bool) -> int:
        try:
            barrier.wait(timeout=10)
            if assign:
                return Client().put(url, proposed, content_type=JSON).status_code
            return Client().delete(path).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = tuple(workers.map(compete, [True, False]))
    assert outcomes in ((200, 422), (404, 204))
    saved = client.get(url).json()
    assert [row["id"] for row in saved["tags"]] == (proposed if outcomes[0] == 200 else payload)["tag_ids"]


def test_stale_save_reports_conflict_even_after_tag_removal(
    admin_client: Client, client: Client, example: tuple[str, dict]
) -> None:
    url, payload = example
    stale = reviewed(client, url, {**payload, "title": "Earlier draft"})
    tag = client.post("/api/records/tags", {"name": "replacement"}, content_type=JSON).json()
    later = reviewed(client, url, {**payload, "tag_ids": [tag["id"]]})
    saved = client.put(url, later, content_type=JSON)
    assert saved.status_code == 200
    path = "/api/records/tags/" + payload["tag_ids"][0]
    request = client.delete(path).json()["approval_request_id"]
    assert admin_client.post(f"/api/security/approval-requests/{request}/approvals").status_code == 200
    assert client.delete(path).status_code == 204
    conflict = client.put(url, stale, content_type=JSON)
    assert conflict.status_code == 409
    assert conflict.json()["reason_code"] == "record_revision_stale"
    assert client.get(url).json() == saved.json()
    assert [row["revision"] for row in client.get(url + "/versions").json()["items"]] == [2, 1]


@pytest.mark.django_db(transaction=True)
def test_upgrade_seeds_complete_restorable_history(
    client: Client, admin_client: Client, example: tuple[str, dict]
) -> None:
    url, payload = example
    category = "/api/records/categories/" + payload["category_id"] + "/content-schema"
    assert (
        client.put(
            category, {"content_schema": {"type": "object", "title": "Next schema"}}, content_type=JSON
        ).status_code
        == 200
    )
    original = client.get(url).json()
    assert original["schema_version"] == 1 and original["category"]["schema_version"] == 2
    call_command("migrate", "records", "0001", verbosity=0, interactive=False)
    call_command("migrate", verbosity=0, interactive=False)
    version = url + "/versions/1"
    snapshot = json.loads(client.get(version).json()["content"])
    assert snapshot["detail"] == original
    assert snapshot["resources"] == payload["resources"]
    change = previewed(
        client, url + "/update-preview", {**payload, "title": "Later", "content": {}, "resources": []}, admin_client
    )
    assert client.put(url, change, content_type=JSON).status_code == 200
    restore = previewed(client, version + "/restore-preview", {"expected_revision": 2}, admin_client)
    restored = client.post(version + "/restore", restore, content_type=JSON)
    assert restored.status_code == 200
    assert restored.json() == {**original, "revision": 3}
    assert json.loads(client.get(url + "/versions/3").json()["content"])["resources"] == payload["resources"]
    assert json.loads(client.get(version).json()["content"]) == snapshot
