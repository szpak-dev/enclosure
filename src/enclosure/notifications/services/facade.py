from dataclasses import dataclass

from wireup import injectable

from ...shared.contracts.actions import ActionEvent
from ...shared.contracts.actor import Actor
from ...shared.contracts.notifications import NoticeKey
from ..errors import NotificationUnavailable
from .inbox.model import InboxFilter, InboxItem, InboxPage, InboxQuery, InboxSummary
from .inbox.service import InboxService
from .receipts.service import ReceiptService
from .recording.service import EventRecorder

__all__ = ["NotificationsService", "InboxFilter", "InboxItem", "InboxPage", "InboxQuery", "InboxSummary"]


@injectable
@dataclass(frozen=True)
class NotificationsService:
    inbox: InboxService
    receipts: ReceiptService
    recorder: EventRecorder

    def record_event(self, event: ActionEvent) -> None:
        self.recorder.record_event(event)

    def require_session(self, actor: Actor) -> None:
        if not actor.is_human_session():
            raise NotificationUnavailable

    def summary(self, actor: Actor) -> InboxSummary:
        self.require_session(actor)
        return self.inbox.summary(actor)

    def find(self, actor: Actor, query: InboxQuery) -> InboxPage:
        self.require_session(actor)
        return self.inbox.find(actor, query)

    def get(self, actor: Actor, key: NoticeKey) -> InboxItem:
        self.require_session(actor)
        return self.inbox.get(actor, key)

    def mark_read(self, actor: Actor, key: NoticeKey) -> InboxItem:
        self.require_session(actor)
        return self.receipts.mark_read(actor, key)

    def mark_unread(self, actor: Actor, key: NoticeKey) -> InboxItem:
        self.require_session(actor)
        return self.receipts.mark_unread(actor, key)

    def mark_all_read(self, actor: Actor) -> InboxSummary:
        self.require_session(actor)
        return self.receipts.mark_all_read(actor)
