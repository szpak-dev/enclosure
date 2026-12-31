from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from ....shared.contracts.notifications import NotificationEntry


class ReceiptKind(StrEnum):
    READ = "read"
    UNREAD = "unread"


@dataclass(frozen=True)
class UnreadNotice:
    kind: str = field(init=False, default=ReceiptKind.UNREAD)


@dataclass(frozen=True)
class ReadNotice:
    read_at: datetime
    kind: str = field(init=False, default=ReceiptKind.READ)


@dataclass(frozen=True)
class InboxItem:
    entry: NotificationEntry
    receipt: UnreadNotice | ReadNotice


@dataclass(frozen=True)
class InboxSummary:
    pending_count: int
    unread_count: int


@dataclass(frozen=True)
class InboxPage:
    items: tuple[InboxItem, ...]
    has_more: bool
    next_offset: int


class InboxFilter(StrEnum):
    PENDING = "pending"
    UNREAD = "unread"
    ALL = "all"


@dataclass(frozen=True)
class InboxQuery:
    filter: InboxFilter
    offset: int
    limit: int
