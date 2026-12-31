from dataclasses import dataclass, field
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
    read_at: datetime = field(metadata={"description": "Time the recipient last marked the notification read."})
    kind: ReceiptKind = VariantTag(ReceiptKind.READ).defaulted("Identifies the ReceiptKind variant.")


@dataclass(frozen=True)
class InboxItem:
    entry: NotificationEntry = field(metadata={"description": "Notification visible to the recipient."})
    receipt: UnreadNotice | ReadNotice = field(
        metadata={"description": "Recipient’s current read status and read time when applicable."}
    )


@dataclass(frozen=True)
class InboxSummary:
    pending_count: int = field(metadata={"description": "Number of visible requests still awaiting a decision."})
    unread_count: int = field(metadata={"description": "Number of visible unread notifications of all kinds."})


@dataclass(frozen=True)
class InboxPage:
    items: tuple[InboxItem, ...] = field(metadata={"description": "Notifications in this page, newest first."})
    has_more: bool = field(metadata={"description": "Whether another page of matching notifications exists."})
    next_cursor: str = field(metadata={"description": "Continuation to use when more notifications are available."})


class InboxFilter(StrEnum):
    """Select pending, unread or all visible notifications."""

    PENDING = "pending"
    UNREAD = "unread"
    ALL = "all"


@dataclass(frozen=True)
class InboxQuery:
    filter: InboxFilter
    after: str
    limit: int
