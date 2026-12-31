from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.actor import Actor
from ....shared.contracts.notifications import NoticeKey, NotificationEntry
from ...errors import NotificationUnavailable
from ..inbox.model import InboxSummary
from .contract import NotificationSource
from .information import InformationSource


@injectable
@dataclass(frozen=True)
class SourceCatalog:
    requests: NotificationSource
    information: InformationSource

    def summary(self, actor: Actor) -> InboxSummary:
        totals = tuple(provider.summary(actor) for provider in self.providers())
        return InboxSummary(sum(x.pending_count for x in totals), sum(x.unread_count for x in totals))

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        entries = {
            entry.key: entry
            for provider in self.providers()
            if (group := tuple(key for key in keys if key.source == provider.source()))
            for entry in provider.entries(actor, group)
        }
        return tuple(entries[key] for key in keys if key in entries)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        for provider in self.providers():
            if provider.source() == key.source:
                return provider.get(actor, key)
        raise NotificationUnavailable

    def providers(self) -> tuple[NotificationSource, ...]:
        return self.requests, self.information
