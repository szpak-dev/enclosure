from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.actor import Actor
from .....shared.contracts.notifications import NoticeKey, NotificationEntry, ReviewSummary, ReviewWindow
from ...facade import SecurityService


@injectable
@dataclass(frozen=True)
class ReviewerInboxAdapter:
    security: SecurityService

    def summary(self, actor: Actor, window: ReviewWindow) -> ReviewSummary:
        return self.security.review_summary(actor, window)

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        return self.security.review_entries(actor, keys)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        return self.security.review_entry(actor, key)
