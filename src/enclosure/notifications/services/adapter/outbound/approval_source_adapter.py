from dataclasses import dataclass

from wireup import injectable

from .....security.services.adapter.inbound.approval_source_adapter import ReviewerInboxAdapter
from .....shared.contracts.actor import Actor
from .....shared.contracts.notifications import NoticeKey, NoticeProvider, NotificationEntry
from ...sources.contract import NotificationSource


@injectable(as_type=NotificationSource)
@dataclass(frozen=True)
class ApprovalSourceAdapter(NotificationSource):
    source_adapter: ReviewerInboxAdapter

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        return self.source_adapter.entries(actor, keys)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        return self.source_adapter.get(actor, key)

    def source(self) -> str:
        return NoticeProvider.APPROVALS
