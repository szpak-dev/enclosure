from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import Client

JSON = "application/json"


def example_reviewer() -> Client:
    user = get_user_model().objects.create_superuser(username=f"example-reviewer-{uuid4().hex}")
    reviewer = Client()
    reviewer.force_login(user)
    return reviewer


def approve_guidance(reviewer: Client, receipt: str) -> None:
    url = f"/api/security/approval-requests/guidance-reviews/{receipt}"
    decision = reviewer.get(url)
    assert decision.status_code == 200, decision.content
    approval = reviewer.post(url + "/approve", {"scope_digest": decision.json()["scope_digest"]}, content_type=JSON)
    assert approval.status_code == 200, approval.content


def previewed(client: Client, path: str, data: dict, reviewer: Client | None = None) -> dict:
    response = client.post(path, data, content_type=JSON)
    assert response.status_code == 200, response.content
    preview = response.json()["properties"] if path.startswith("/siren/") else response.json()
    if preview["requires_approval"]:
        assert reviewer is not None
        approve_guidance(reviewer, preview["receipt"])
    return {**data, "receipt": preview["receipt"]}
