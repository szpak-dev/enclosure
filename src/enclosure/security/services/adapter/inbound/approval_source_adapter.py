from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.actor import Actor
from .....shared.contracts.notifications import NoticeKey, NotificationEntry
from ...facade import SecurityService


@injectable
@dataclass(frozen=True)
class ReviewerInboxAdapter:
    security: SecurityService

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        return self.security.review_entries(actor, keys)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        return self.security.review_entry(actor, key)
