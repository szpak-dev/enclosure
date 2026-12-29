import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connections
from django.test import Client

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
