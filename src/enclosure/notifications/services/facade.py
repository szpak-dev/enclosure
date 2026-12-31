from dataclasses import dataclass

from wireup import injectable

from ...shared.contracts.actions import ActionEvent
from ...shared.contracts.actor import Actor
from ...shared.contracts.notifications import NoticeKey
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

    def summary(self, actor: Actor) -> InboxSummary:
        return self.inbox.summary(actor)

    def find(self, actor: Actor, query: InboxQuery) -> InboxPage:
        return self.inbox.find(actor, query)

    def get(self, actor: Actor, key: NoticeKey) -> InboxItem:
        return self.inbox.get(actor, key)

    def mark_read(self, actor: Actor, key: NoticeKey) -> InboxItem:
        return self.receipts.mark_read(actor, key)

    def mark_unread(self, actor: Actor, key: NoticeKey) -> InboxItem:
        return self.receipts.mark_unread(actor, key)

    def mark_all_read(self, actor: Actor) -> InboxSummary:
        return self.receipts.mark_all_read(actor)
