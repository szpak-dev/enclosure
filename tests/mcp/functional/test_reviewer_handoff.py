from urllib.parse import urlsplit

import pytest
from asgiref.sync import async_to_sync, sync_to_async
from django.test import Client

from tests.guidance_reviews import example_reviewer
from tests.security.test_api import create_diagram_set

from .test_runtime import ConfiguredApplication, PublicMcpClient

pytestmark = pytest.mark.django_db(transaction=True)


def test_browser_operations_are_documented_but_unavailable_in_machine_discovery(client: Client) -> None:
    schema = client.get("/api/openapi.json").json()
    browser = {
        operation["operationId"]
        for path in schema["paths"].values()
        for operation in path.values()
        if operation.get("x-browser-only")
    }
    assert {
        "get_session",
        "login",
        "logout",
        "find_pending_approvals",
        "get_notification_summary",
        "find_notifications",
        "get_notification",
        "mark_notification_read",
        "mark_notification_unread",
        "mark_all_notifications_read",
        "approve_operation",
        "reject_operation",
        "approve_guidance_review",
    } <= browser
    catalogue = async_to_sync(PublicMcpClient(ConfiguredApplication()).list_tools)()
    tools = {tool.name for tool in catalogue.tools}
    assert tools.isdisjoint(browser)
    assert {"get_approval_request", "get_guidance_review", "delete_diagram_set"} <= tools


def test_machine_request_waits_for_explicit_siren_decision_then_retries_once(
    client: Client, admin_client: Client
) -> None:
    colleague = example_reviewer()
    target = create_diagram_set(client, "Example shared review")
    diagram_set_id = str(target["id"])
    request_id = async_to_sync(request_and_retry)(diagram_set_id, admin_client, colleague)
    assert client.get(f"/api/diagram-sets/{diagram_set_id}").status_code == 404
    assert admin_client.get(f"/api/security/approval-requests/{request_id}").json()["state"] == "consumed"


async def request_and_retry(diagram_set_id: str, reviewer: Client, colleague: Client) -> str:
    arguments = {"diagram_set_id": diagram_set_id}
    async with PublicMcpClient(ConfiguredApplication()).session() as (agent, http):
        await agent.initialize()
        pending = await agent.call_tool("delete_diagram_set", arguments)
        assert pending.is_error
        assert pending.structured_content
        data = pending.structured_content["data"]
        assert data["reason_code"] == "destructive_approval_required"
        request_id = data["approval_request_id"]
        await sync_to_async(decide_in_browser)(reviewer, colleague, request_id)
        assert (await http.get(f"/api/diagram-sets/{diagram_set_id}")).status_code == 200
        inspection = await agent.call_tool("get_approval_request", {"approval_request_id": request_id})
        assert inspection.structured_content
        assert inspection.structured_content["data"]["state"] == "approved"
        assert inspection.structured_content["data"]["can_decide"] is False
        completed = await agent.call_tool("delete_diagram_set", arguments)
        assert not completed.is_error
        return request_id


def decide_in_browser(admin_client: Client, colleague: Client, request_id: str) -> None:
    summary = "/api/notifications/summary"
    for reviewer in (admin_client, colleague):
        assert reviewer.get(summary).json() == {"pending_count": 1, "unread_count": 1}

    accept = "application/vnd.siren+json"
    inbox = admin_client.get(
        "/siren/notifications", {"filter": "pending", "after": "first", "limit": 25}, HTTP_ACCEPT=accept
    )
    assert inbox.status_code == 200, inbox.content
    page = inbox.json()
    (item,) = page["entities"]
    entry = item["properties"]["entry"]
    assert entry["key"] == {"source": "approvals", "item_id": request_id}
    assert item["properties"]["receipt"] == {"kind": "unread"}
    mark = next(a for a in page["actions"] if a["name"] == "mark_notification_read")
    read = admin_client.post(
        urlsplit(mark["href"]).path, entry["key"], content_type="application/json", HTTP_ACCEPT=accept
    )
    assert read.status_code == 200, read.content
    assert admin_client.get(summary).json() == {"pending_count": 1, "unread_count": 0}
    assert colleague.get(summary).json() == {"pending_count": 1, "unread_count": 1}

    detail = admin_client.get(entry["destination"]["href"].removeprefix("#"), HTTP_ACCEPT=accept).json()
    assert detail["properties"]["can_decide"] is True
    approve = next(a for a in detail["actions"] if a["name"] == "approve_operation")
    decision = admin_client.post(
        urlsplit(approve["href"]).path, {}, content_type="application/json", HTTP_ACCEPT=accept
    )
    assert decision.status_code == 200, decision.content
    assert admin_client.get(summary).json() == {"pending_count": 0, "unread_count": 0}
    assert colleague.get(summary).json() == {"pending_count": 0, "unread_count": 1}
