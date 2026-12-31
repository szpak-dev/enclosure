from dataclasses import dataclass

from wireup import injectable

from .....security.services.adapter.inbound.approval_source_adapter import ReviewerInboxAdapter
from .....shared.contracts.actor import Actor
from .....shared.contracts.notifications import NoticeKey, NoticeProvider, NotificationEntry
from ...inbox.model import InboxSummary
from ...repository import NotificationsRepository
from ...sources.contract import NotificationSource


@injectable(as_type=NotificationSource)
@dataclass(frozen=True)
class ApprovalSourceAdapter(NotificationSource):
    source_adapter: ReviewerInboxAdapter
    repository: NotificationsRepository

    def summary(self, actor: Actor) -> InboxSummary:
        unread = self.repository.unread_ids(actor.id, self.source())
        visible = self.source_adapter.summary(actor, unread)
        pending = self.repository.count_delivered(actor.id, self.source(), visible.pending_ids)
        return InboxSummary(pending, visible.unread_count)

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        return self.source_adapter.entries(actor, keys)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        return self.source_adapter.get(actor, key)

    def source(self) -> NoticeProvider:
        return NoticeProvider.APPROVALS
