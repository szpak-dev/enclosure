from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from unittest.mock import patch

import pytest
from django.contrib.auth.models import Permission, User
from django.db import connections
from django.test import Client, override_settings

from tests.guidance_reviews import example_reviewer
from tests.security.test_api import create_diagram_set

pytestmark = pytest.mark.django_db
QUEUE = "/api/security/pending-approvals"
REQUESTS = "/api/security/approval-requests"
SUMMARY = "/api/notifications/summary"


@pytest.fixture
def reviewer() -> User:
    account = User.objects.create_user(username="example-reviewer")
    account.user_permissions.set(
        Permission.objects.filter(content_type__app_label="security", codename__in=["invoke_read", "approve_operation"])
    )
    return account


@pytest.fixture
def target(client: Client) -> str:
    return f"/api/diagram-sets/{create_diagram_set(client, 'Example set')['id']}"


def signed_in(account: User) -> Client:
    browser = Client()
    browser.force_login(account)
    return browser


def request_deletion(client: Client, target: str) -> str:
    response = client.delete(target)
    assert response.status_code == 409, response.content
    assert response.json()["reason_code"] == "destructive_approval_required"
    return response.json()["approval_request_id"]


def pending_ids(browser: Client) -> list[str]:
    response = browser.get(QUEUE)
    assert response.status_code == 200, response.content
    return [item["id"] for item in response.json()["items"]]


def test_requester_can_inspect_but_development_permissions_cannot_decide(
    client: Client, reviewer_client: Client, target: str
) -> None:
    request_id = request_deletion(client, target)
    url = f"{REQUESTS}/{request_id}"
    assert client.get(QUEUE).status_code == 401
    assert client.post(url + "/approvals").status_code == 401
    assert client.post(url + "/rejections").status_code == 401
    inspection = client.get(url).json()
    assert inspection["state"] == "pending"
    assert inspection["can_decide"] is False
    assert reviewer_client.get(url).json() == {**inspection, "can_decide": True}


def test_late_reviewer_cannot_use_another_assignment_or_its_cursor(client: Client, reviewer: User, target: str) -> None:
    assigned = signed_in(reviewer)
    request_id = request_deletion(client, target)
    url = f"{REQUESTS}/{request_id}"
    cursor = assigned.get(QUEUE).json()["end_cursor"]
    late = example_reviewer()
    assert late.get(QUEUE, {"after": "invalid"}).status_code == 422
    assert late.get(QUEUE, {"after": cursor}).status_code == 404
    assert late.get(url).status_code == 404
    assert late.post(url + "/approvals").status_code == 404
    assert late.post(url + "/rejections").status_code == 404
    assert request_deletion(client, target) == request_id
    assert pending_ids(late) == []
    assert pending_ids(assigned) == [request_id]

    reviewer.delete()
    assert pending_ids(late) == []
    assert request_deletion(client, target) == request_id
    assert pending_ids(late) == [request_id]
    assert late.post(url + "/rejections").json()["state"] == "rejected"
    assert pending_ids(late) == []


@pytest.mark.parametrize(("revoked", "denial"), [("invoke_read", 404), ("approve_operation", 403)])
def test_each_permission_is_rechecked_before_inspection_and_decision(
    client: Client, reviewer: User, target: str, revoked: str, denial: int
) -> None:
    browser = signed_in(reviewer)
    request_id = request_deletion(client, target)
    url = f"{REQUESTS}/{request_id}"
    assert browser.get(url).json()["can_decide"] is True
    permission = reviewer.user_permissions.get(codename=revoked)
    reviewer.user_permissions.remove(permission)
    key = {"source": "approvals", "item_id": request_id}
    assert browser.get(SUMMARY).json() == {"pending_count": 0, "unread_count": 0}
    assert browser.get("/api/notifications/item", key).status_code == 404
    assert browser.post("/api/notifications/read", key, content_type="application/json").status_code == 404
    assert browser.post("/api/notifications/read-all").status_code == 200
    assert browser.get(QUEUE).status_code == 404
    assert browser.get(url).status_code == 404
    assert browser.post(url + "/rejections").status_code == denial
    assert browser.post(url + "/approvals").status_code == denial

    reviewer.user_permissions.add(permission)
    assert browser.get(SUMMARY).json() == {"pending_count": 1, "unread_count": 1}
    assert pending_ids(browser) == [request_id]
    assert browser.post(url + "/approvals").json()["state"] == "approved"
    assert pending_ids(browser) == []


def test_inactive_reviewer_gets_no_assignment_until_requester_retries(
    client: Client, reviewer: User, target: str
) -> None:
    reviewer.is_active = False
    reviewer.save()
    request_id = request_deletion(client, target)
    reviewer.is_active = True
    reviewer.save()
    browser = signed_in(reviewer)
    assert pending_ids(browser) == []
    assert browser.get(f"{REQUESTS}/{request_id}").status_code == 404
    assert request_deletion(client, target) == request_id
    assert pending_ids(browser) == [request_id]


def test_expiry_keeps_the_unread_notice_but_removes_the_decision(
    client: Client, reviewer_client: Client, target: str
) -> None:
    request_id = request_deletion(client, target)
    url = f"{REQUESTS}/{request_id}"
    expiry = datetime.fromisoformat(reviewer_client.get(url).json()["expires_at"])
    assert reviewer_client.get(SUMMARY).json() == {"pending_count": 1, "unread_count": 1}
    with patch("django.utils.timezone.now", return_value=expiry + timedelta(seconds=1)):
        assert reviewer_client.get(SUMMARY).json() == {"pending_count": 0, "unread_count": 1}
        assert pending_ids(reviewer_client) == []
        assert reviewer_client.post(url + "/approvals").status_code == 409
        assert reviewer_client.post(url + "/rejections").status_code == 409
        key = {"source": "approvals", "item_id": request_id}
        notice = reviewer_client.get("/api/notifications/item", key).json()
        assert notice["entry"]["work"]["state"] == "closed"
        assert notice["receipt"] == {"kind": "unread"}
        assert client.get(target).status_code == 200


def test_immediate_expiry_closes_inspection_and_retry_creates_fresh_work(
    client: Client, reviewer: User, target: str
) -> None:
    browser = signed_in(reviewer)
    with override_settings(SECURITY_APPROVAL_TTL_SECONDS=0):
        expired = request_deletion(client, target)
    inspection = client.get(f"{REQUESTS}/{expired}").json()
    assert inspection["state"] == "expired"
    assert inspection["can_decide"] is False
    assert pending_ids(browser) == []
    fresh = request_deletion(client, target)
    assert fresh != expired
    assert pending_ids(browser) == [fresh]


def test_another_actor_cannot_consume_the_requesters_approval(
    client: Client, reviewer_client: Client, target: str
) -> None:
    request_id = request_deletion(client, target)
    url = f"{REQUESTS}/{request_id}"
    assert reviewer_client.post(url + "/approvals").status_code == 200
    other = request_deletion(reviewer_client, target)
    assert other != request_id
    assert client.get(f"{REQUESTS}/{other}").status_code == 404
    assert client.get(url).json()["state"] == "approved"
    assert client.get(target).status_code == 200
    assert client.delete(target).status_code == 204
    assert reviewer_client.get(url).json()["state"] == "consumed"
    assert pending_ids(reviewer_client) == [other]


@pytest.mark.django_db(transaction=True)
def test_competing_decisions_leave_one_authoritative_outcome_for_both_reviewers(
    client: Client, reviewer: User, target: str
) -> None:
    first, second = signed_in(reviewer), example_reviewer()
    request_id = request_deletion(client, target)
    url = f"{REQUESTS}/{request_id}"
    barrier = Barrier(2)

    def decide(browser: Client, action: str) -> int:
        try:
            barrier.wait(timeout=10)
            return browser.post(f"{url}/{action}").status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        approval = pool.submit(decide, first, "approvals")
        rejection = pool.submit(decide, second, "rejections")
        assert sorted([approval.result(), rejection.result()]) == [200, 409]

    outcome = "approved" if approval.result() == 200 else "rejected"
    for browser in (first, second):
        assert pending_ids(browser) == []
        inspection = browser.get(url).json()
        assert inspection["state"] == outcome
        assert inspection["can_decide"] is False


def test_queue_orders_by_expiry_and_continues_after_the_cursor_request_is_resolved(
    client: Client, reviewer: User, target: str
) -> None:
    browser = signed_in(reviewer)
    with override_settings(SECURITY_APPROVAL_TTL_SECONDS=7200):
        last = request_deletion(client, target)
    expected = []
    with override_settings(SECURITY_APPROVAL_TTL_SECONDS=3600):
        for index in range(25):
            created = create_diagram_set(client, f"Example set {index}")
            expected.append(request_deletion(client, f"/api/diagram-sets/{created['id']}"))

    page = browser.get(QUEUE).json()
    assert page["first_page"] is True
    assert page["has_more"] is True
    assert [item["id"] for item in page["items"]] == expected
    assert page["end_cursor"] == expected[-1]
    assert browser.post(f"{REQUESTS}/{expected[-1]}/rejections").status_code == 200
    tail = browser.get(QUEUE, {"after": page["end_cursor"]}).json()
    assert tail["first_page"] is False
    assert tail["has_more"] is False
    assert [item["id"] for item in tail["items"]] == [last]
    assert tail["items"][0]["browser"] == f"#/siren/security/approval-requests/{last}"
    assert pending_ids(browser) == [*expected[:-1], last]
