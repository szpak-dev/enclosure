from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.actor import Actor
from ....shared.contracts.notifications import (
    NoticeKey,
    NoticeLimit,
    NoticeWindow,
    RequestStatus,
    WorkKind,
)
from ..repository import NotificationsRepository
from ..sources.catalog import SourceCatalog
from .model import InboxFilter, InboxItem, InboxPage, InboxQuery, InboxSummary, ReadNotice, ReceiptKind, UnreadNotice


@injectable
@dataclass(frozen=True)
class InboxService:
    sources: SourceCatalog
    repository: NotificationsRepository

    def summary(self, actor: Actor) -> InboxSummary:
        offset = pending = unread = 0
        while True:
            page = self.find(actor, InboxQuery(InboxFilter.ALL, offset, NoticeLimit.MAXIMUM))
            for item in page.items:
                work = item.entry.work
                pending += work.kind == WorkKind.REQUEST and work.state == RequestStatus.PENDING
                unread += item.receipt.kind == ReceiptKind.UNREAD
            if not page.has_more:
                return InboxSummary(pending, unread)
            offset = page.next_offset

    def find(self, actor: Actor, query: InboxQuery) -> InboxPage:
        result: list[InboxItem] = []
        offset = query.offset
        while True:
            keys = self.repository.delivered(actor.id, NoticeWindow(offset, NoticeLimit.MAXIMUM))
            entries = {entry.key: entry for entry in self.sources.entries(actor, keys)}
            reads = {row.key: row.changed_at for row in self.repository.latest(actor.id, tuple(entries)) if row.read}
            for key in keys:
                if key in entries:
                    entry = entries[key]
                    pending = entry.work.kind == WorkKind.REQUEST and entry.work.state == RequestStatus.PENDING
                    if (
                        query.filter == InboxFilter.ALL
                        or (query.filter == InboxFilter.PENDING and pending)
                        or (query.filter == InboxFilter.UNREAD and key not in reads)
                    ):
                        if len(result) == query.limit:
                            return InboxPage(tuple(result), True, offset)
                        result.append(InboxItem(entry, ReadNotice(reads[key]) if key in reads else UnreadNotice()))
                offset += 1
            if len(keys) < NoticeLimit.MAXIMUM:
                return InboxPage(tuple(result), False, offset)

    def get(self, actor: Actor, key: NoticeKey) -> InboxItem:
        self.repository.require_delivery(actor.id, key)
        entry = self.sources.get(actor, key)
        changes = self.repository.latest(actor.id, (key,))
        return InboxItem(entry, ReadNotice(changes[0].changed_at) if changes and changes[0].read else UnreadNotice())
