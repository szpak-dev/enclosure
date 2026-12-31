from dataclasses import dataclass

from django.utils import timezone
from wireup import injectable

from .....security.services.adapter.inbound.approval_source_adapter import ReviewerInboxAdapter
from .....shared.contracts.actor import Actor
from .....shared.contracts.notifications import NoticeKey, NoticeLimit, NoticeProvider, NoticeWindow, NotificationEntry
from ...inbox.model import InboxSummary
from ...repository import NotificationsRepository
from ...sources.contract import NotificationSource


@injectable(as_type=NotificationSource)
@dataclass(frozen=True)
class ApprovalSourceAdapter(NotificationSource):
    source_adapter: ReviewerInboxAdapter
    repository: NotificationsRepository

    def summary(self, actor: Actor) -> InboxSummary:
        pending = unread = 0
        as_of = timezone.now()
        window = NoticeWindow("", NoticeLimit.MAXIMUM)
        while True:
            batch = self.repository.review_window(actor.id, self.source(), window, as_of)
            if batch.item_ids:
                visible = self.source_adapter.summary(actor, batch)
                pending += visible.pending_count
                unread += visible.unread_count
            if len(batch.item_ids) < window.limit:
                return InboxSummary(pending, unread)
            window = NoticeWindow(batch.item_ids[-1], window.limit)

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        return self.source_adapter.entries(actor, keys)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        return self.source_adapter.get(actor, key)

    def source(self) -> NoticeProvider:
        return NoticeProvider.APPROVALS
