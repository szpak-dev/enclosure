from pathlib import Path

import pytest
from django.test import Client

from tests.conformance.fixtures.api import Api
from tests.conformance.fixtures.documents import Documents
from tests.conformance.fixtures.factory import Factory
from tests.guidance_reviews import example_reviewer
from tests.projects.api.support import discover, python_project, registration

JSON = "application/json"


@pytest.mark.django_db
def test_same_proposal_requires_the_new_project_scope_and_only_queues_the_review(
    client: Client, reviewer_client: Client, tmp_path: Path
) -> None:
    dependencies = Factory(Api(client), Documents()).dependencies()
    preview = f"/api/records/{dependencies['record_id']}/delete-preview"
    reviews = "/api/security/approval-requests/guidance-reviews"
    queue = "/api/security/pending-approvals"
    proposal = {"expected_revision": 1}

    initial = client.post(preview, proposal, content_type=JSON).json()
    assert initial["requires_approval"] is False
    original = f"{reviews}/{initial['receipt']}"
    assert reviewer_client.get(original).status_code == 404
    assert reviewer_client.get(queue).json()["items"] == []
    previous = client.get(original).json()
    assert previous["can_decide"] is False

    python_project(tmp_path)
    project = client.post("/api/projects", registration(discover(client, tmp_path), dependencies), content_type=JSON)
    assert project.status_code == 201, project.content
    shared = client.post(preview, proposal, content_type=JSON).json()
    assert shared["requires_approval"] is True
    receipt = shared["receipt"]
    review = f"{reviews}/{receipt}"
    assert (
        reviewer_client.post(
            review + "/approve", {"scope_digest": previous["scope_digest"]}, content_type=JSON
        ).status_code
        == 409
    )
    late = example_reviewer()
    assert late.get(review).status_code == 404
    assert client.post(preview, proposal, content_type=JSON).json()["receipt"] == receipt
    assert late.get(queue).json()["items"] == []

    (item,) = reviewer_client.get(queue).json()["items"]
    assert item["id"] == receipt
    assert item["browser"] == shared["browser"]
    linked = reviewer_client.get(item["browser"].removeprefix("#"), HTTP_ACCEPT="application/vnd.siren+json")
    assert linked.status_code == 200, linked.content
    decision = linked.json()["properties"]
    assert decision["can_decide"] is True
    assert decision["request"]["state"] == "pending"
    assert [entry["id"] for entry in decision["impact"]["projects"]] == [project.json()["project"]["id"]]
    assert reviewer_client.get(f"/api/security/approval-requests/{receipt}").json()["can_decide"] is False
    confirmation = {"scope_digest": decision["scope_digest"]}
    assert late.post(review + "/approve", confirmation, content_type=JSON).status_code == 404
    assert reviewer_client.post(review + "/approve", confirmation, content_type=JSON).json()["state"] == "approved"
    assert reviewer_client.get(queue).json()["items"] == []
    assert reviewer_client.get(review).json()["can_decide"] is False
