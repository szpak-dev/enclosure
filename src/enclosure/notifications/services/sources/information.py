from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.actor import Actor
from ....shared.contracts.notifications import Information, NoticeKey, NoticeProvider, NotificationEntry
from ..inbox.model import InboxSummary
from ..repository import NotificationsRepository
from .contract import NotificationSource


@injectable
@dataclass(frozen=True)
class InformationSource(NotificationSource):
    repository: NotificationsRepository

    def summary(self, actor: Actor) -> InboxSummary:
        return InboxSummary(0, self.repository.information_unread(actor.id))

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        return tuple(
            NotificationEntry(
                NoticeKey(source=self.source(), item_id=row.id),
                row.content.title,
                row.content.description,
                row.created_at,
                Information(),
                row.content.destination,
            )
            for row in self.repository.bulletins(actor.id, keys)
        )

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        row = self.repository.bulletin(actor.id, key.item_id)
        return NotificationEntry(
            key, row.content.title, row.content.description, row.created_at, Information(), row.content.destination
        )

    def source(self) -> NoticeProvider:
        return NoticeProvider.INFORMATION
