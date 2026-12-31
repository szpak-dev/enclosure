from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

import pydantic.dataclasses

from ....shared.contracts.notifications import NotificationEntry
from ....shared.contracts.variants import VariantTag


class ReceiptKind(StrEnum):
    READ = "read"
    UNREAD = "unread"


@pydantic.dataclasses.dataclass(frozen=True)
class UnreadNotice:
    kind: ReceiptKind = VariantTag(ReceiptKind.UNREAD).defaulted("Identifies the ReceiptKind variant.")


@pydantic.dataclasses.dataclass(frozen=True)
class ReadNotice:
    read_at: datetime
    kind: ReceiptKind = VariantTag(ReceiptKind.READ).defaulted("Identifies the ReceiptKind variant.")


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
    next_cursor: str


class InboxFilter(StrEnum):
    PENDING = "pending"
    UNREAD = "unread"
    ALL = "all"


@dataclass(frozen=True)
class InboxQuery:
    filter: InboxFilter
    after: str
    limit: int
