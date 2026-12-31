from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from threading import Barrier

import pytest
from django.contrib.auth.models import User
from django.db import connections, transaction
from django.http import HttpResponse
from django.test import Client
from django.utils import timezone
from pydantic import TypeAdapter, ValidationError

from enclosure.notifications.errors import ConflictingEvent
from enclosure.notifications.services.facade import InboxPage
from enclosure.shared.contracts.actions import ActionEvent, ActionOrigin
from enclosure.shared.contracts.notifications import BulletinContent, InlineNotice, NoticeKey, NoticeLink

pytestmark = pytest.mark.django_db


@dataclass(frozen=True)
class Inbox:
    recipient: str
    client: Client

    def page(self, selection: str = "all", limit: int = 100, after: str = "first") -> InboxPage:
        response = self.client.get("/api/notifications", {"filter": selection, "limit": limit, "after": after})
        assert response.status_code == 200, response.content
        return TypeAdapter(InboxPage).validate_json(response.content)

    def access(self, operation: str, key: dict[str, str]) -> HttpResponse:
        if operation == "item":
            return self.client.get("/api/notifications/item", key)
        return self.client.post(f"/api/notifications/{operation}", key, content_type="application/json")

    def receipt(self, operation: str, key: NoticeKey) -> dict[str, str]:
        response = self.access(operation, key.model_dump(mode="json"))
        assert response.status_code == 200, response.content
        return response.json()["receipt"]

    def counts(self, unread: int) -> None:
        response = self.client.get("/api/notifications/summary")
        assert response.status_code == 200
        assert response.json() == {"pending_count": 0, "unread_count": unread}


@pytest.fixture
def inbox(client: Client) -> Inbox:
    user = User.objects.create_user(username="example-recipient")
    client.force_login(user)
    return Inbox(str(user.pk), client)


@pytest.fixture
def other() -> Inbox:
    user = User.objects.create_user(username="example-other")
    client = Client()
    client.force_login(user)
    return Inbox(str(user.pk), client)


@pytest.fixture
def event(inbox: Inbox) -> ActionEvent:
    return ActionEvent(
        origin=ActionOrigin("example", frozenset({"example_first", "example_second"})),
        action="example_first",
        event_id="example-event",
        occurred_at=timezone.now() - timedelta(days=1),
        recipients=(inbox.recipient,),
        content=BulletinContent("Example title", "Example description", InlineNotice()),
    )


def test_foreign_detail_and_receipts_are_indistinguishable_from_missing(
    inbox: Inbox, other: Inbox, event: ActionEvent
) -> None:
    event.emit()
    key = inbox.page().items[0].entry.key.model_dump(mode="json")
    for operation in ("item", "read", "unread"):
        foreign = other.access(operation, key)
        missing = other.access(operation, {**key, "item_id": "example-missing"})
        assert foreign.status_code == missing.status_code == 404
        assert foreign.json() == missing.json()
        assert inbox.access(operation, {**key, "source": "approvals"}).status_code == 404
    assert not other.page().items
    other.counts(0)
    inbox.counts(1)


def test_cursor_for_another_recipient_cannot_be_used_to_skip_deliveries(
    inbox: Inbox, other: Inbox, event: ActionEvent
) -> None:
    event.emit()
    replace(
        event,
        event_id="example-older",
        occurred_at=event.occurred_at - timedelta(days=1),
        recipients=(inbox.recipient, other.recipient),
    ).emit()
    page = inbox.page(limit=1)
    assert page.has_more
    response = other.client.get("/api/notifications", {"filter": "all", "limit": 1, "after": page.next_cursor})
    assert response.status_code == 404
    assert other.page().items == inbox.page(after=page.next_cursor).items


@pytest.mark.parametrize("operation", ["item", "read", "unread"])
def test_notice_key_rejects_invalid_ids_and_counts_unicode_code_points(inbox: Inbox, operation: str) -> None:
    maximum = "example" + "🟠" * 248
    for value in ("", "example\x00item", maximum + "x"):
        assert inbox.access(operation, {"source": "information", "item_id": value}).status_code == 422
    assert inbox.access(operation, {"source": "information", "item_id": maximum}).status_code == 404


@pytest.mark.parametrize("invalid", [{"limit": 0}, {"limit": 101}, {"after": "example-invalid"}, {"filter": "example"}])
def test_invalid_page_requests_are_rejected(inbox: Inbox, invalid: dict[str, str | int]) -> None:
    response = inbox.client.get("/api/notifications", {"filter": "all", "limit": 1, **invalid})
    assert response.status_code == 422


@pytest.mark.parametrize("href", ["https://example.org/", "#//example.org", "#/\\example", "#/example path"])
def test_bulletin_links_require_local_resource_destinations(href: str) -> None:
    with pytest.raises(ValidationError):
        NoticeLink(href)


def test_conflicting_replay_aborts_the_source_transaction_without_expanding_access(
    inbox: Inbox, other: Inbox, event: ActionEvent
) -> None:
    event.emit()
    original = inbox.page()
    for conflict in (
        replace(event, recipients=(inbox.recipient, other.recipient)),
        replace(event, content=BulletinContent("Example changed", "Example description", InlineNotice())),
        replace(event, occurred_at=event.occurred_at + timedelta(seconds=1)),
    ):
        with pytest.raises(ConflictingEvent), transaction.atomic():
            User.objects.create_user(username="example-transaction")
            conflict.emit()
        assert not User.objects.filter(username="example-transaction").exists()
    assert inbox.page() == original
    assert not other.page().items


def test_source_rollback_removes_delivery_and_allows_retry(inbox: Inbox, event: ActionEvent) -> None:
    with transaction.atomic():
        event.emit()
        inbox.counts(1)
        transaction.set_rollback(True)
    assert not inbox.page().items
    event.emit()
    inbox.counts(1)


def test_disabled_omitted_and_empty_audience_events_do_not_claim_an_occurrence(
    inbox: Inbox, event: ActionEvent
) -> None:
    replace(event, origin=ActionOrigin("example", frozenset())).emit()
    replace(event, origin=ActionOrigin("example", frozenset({"example_first_extra"}))).emit()
    replace(event, recipients=()).emit()
    assert not inbox.page().items
    event.emit()
    replace(event, action="example_second").emit()
    replace(event, origin=ActionOrigin("example_other", frozenset({"example_first"}))).emit()
    assert len({item.entry.key for item in inbox.page().items}) == 3
    inbox.counts(3)


@pytest.mark.django_db(transaction=True)
def test_simultaneous_replays_deliver_once(inbox: Inbox, event: ActionEvent) -> None:
    start = Barrier(2, timeout=10)

    def publish() -> None:
        try:
            start.wait()
            with transaction.atomic():
                event.emit()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        attempts = [workers.submit(publish) for _ in range(2)]
        for attempt in attempts:
            attempt.result()
    inbox.counts(1)
    assert len(inbox.page().items) == 1


def test_receipts_are_personal_and_only_new_read_transitions_get_a_new_time(
    inbox: Inbox, other: Inbox, event: ActionEvent
) -> None:
    shared = replace(event, recipients=(inbox.recipient, other.recipient, inbox.recipient))
    shared.emit()
    (item,) = inbox.page().items
    key = item.entry.key
    assert inbox.receipt("item", key) == {"kind": "unread"}
    inbox.counts(1)
    before = timezone.now()
    first = inbox.receipt("read", key)
    assert first["kind"] == "read"
    assert before <= datetime.fromisoformat(first["read_at"]) <= timezone.now()
    replace(shared, recipients=(other.recipient, inbox.recipient)).emit()
    assert inbox.receipt("read", key) == first
    assert not inbox.page("unread").items
    inbox.counts(0)
    assert inbox.receipt("unread", key) == {"kind": "unread"}
    assert inbox.page("unread").items == (item,)
    inbox.counts(1)
    second = inbox.receipt("read", key)
    assert datetime.fromisoformat(second["read_at"]) > datetime.fromisoformat(first["read_at"])
    assert inbox.receipt("item", key) == second
    assert other.receipt("item", key) == {"kind": "unread"}
    other.counts(1)


def test_information_preserves_optional_destinations_and_never_counts_as_pending(
    inbox: Inbox, event: ActionEvent
) -> None:
    linked = BulletinContent("Example linked", "Example details", NoticeLink("#/example"))
    later = (event.occurred_at + timedelta(hours=1)).replace(microsecond=123000)
    replace(event, event_id="example-linked", content=linked, occurred_at=later).emit()
    event.emit()
    first, second = inbox.page().items
    assert first.entry.destination == linked.destination
    assert first.entry.title == linked.title
    assert first.entry.description == linked.description
    assert first.entry.created_at == later
    assert second.entry.destination == InlineNotice()
    assert first.entry.work.kind == second.entry.work.kind == "information"
    assert not inbox.page("pending").items
    inbox.counts(2)


def test_mark_all_and_filtered_continuation_across_a_full_page_of_tied_deliveries(
    inbox: Inbox, other: Inbox, event: ActionEvent
) -> None:
    for index in range(102):
        replace(event, event_id=f"example-{index}", recipients=(inbox.recipient, other.recipient)).emit()
    first = inbox.page(limit=100)
    assert len(first.items) == 100
    assert first.has_more
    last = inbox.page(after=first.next_cursor)
    assert len(last.items) == 2
    assert not last.has_more
    assert len({item.entry.key for item in (*first.items, *last.items)}) == 102
    original = inbox.receipt("read", first.items[0].entry.key)
    unread = inbox.page("unread")
    assert unread.has_more
    assert unread.items == (*first.items[1:], last.items[0])
    assert inbox.page("unread", after=unread.next_cursor).items == last.items[1:]

    result = inbox.client.post("/api/notifications/read-all")
    assert result.status_code == 200
    assert result.json() == {"pending_count": 0, "unread_count": 0}
    assert inbox.receipt("item", first.items[0].entry.key) == original
    assert not inbox.page("unread").items
    other.counts(102)
    replace(event, occurred_at=timezone.now()).emit()
    inbox.counts(1)
    assert len(inbox.page("unread").items) == 1
