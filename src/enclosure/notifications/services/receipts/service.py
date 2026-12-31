from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone
from wireup import injectable

from ....shared.contracts.actor import Actor
from ....shared.contracts.notifications import NoticeKey, NoticeLimit
from ....shared.contracts.pagination import CursorStart
from ..inbox.model import InboxFilter, InboxItem, InboxQuery, InboxSummary
from ..inbox.service import InboxService
from ..repository import NotificationsRepository


@injectable
@dataclass(frozen=True)
class ReceiptService:
    inbox: InboxService
    repository: NotificationsRepository

    @transaction.atomic
    def mark_read(self, actor: Actor, key: NoticeKey) -> InboxItem:
        self.repository.lock_recipient(actor.id)
        self.inbox.get(actor, key)
        self.repository.transition(actor.id, (key,), True, timezone.now())
        return self.inbox.get(actor, key)

    @transaction.atomic
    def mark_unread(self, actor: Actor, key: NoticeKey) -> InboxItem:
        self.repository.lock_recipient(actor.id)
        self.inbox.get(actor, key)
        self.repository.transition(actor.id, (key,), False, timezone.now())
        return self.inbox.get(actor, key)

    @transaction.atomic
    def mark_all_read(self, actor: Actor) -> InboxSummary:
        self.repository.lock_recipient(actor.id)
        now = timezone.now()
        after = CursorStart.FIRST
        while True:
            page = self.inbox.find(actor, InboxQuery(InboxFilter.UNREAD, after, NoticeLimit.MAXIMUM))
            self.repository.transition(actor.id, tuple(item.entry.key for item in page.items), True, now)
            if not page.has_more:
                return self.inbox.summary(actor)
            after = page.next_cursor
