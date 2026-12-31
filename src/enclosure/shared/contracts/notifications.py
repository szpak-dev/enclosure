from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum, StrEnum

from pydantic import BaseModel, Field
from pydantic.dataclasses import dataclass as validated_dataclass

from .variants import VariantTag


class NoticeLimit(IntEnum):
    DEFAULT = 25
    MAXIMUM = 100
    ITEM_ID = 255


class WorkKind(StrEnum):
    INFORMATION = "information"
    REQUEST = "request"


class DestinationKind(StrEnum):
    INLINE = "inline"
    LINK = "link"


class NoticeProvider(StrEnum):
    APPROVALS = "approvals"
    INFORMATION = "information"


@dataclass(frozen=True)
class NoticeWindow:
    after: str
    limit: int


class NoticeKey(BaseModel, frozen=True):
    source: NoticeProvider = Field(description="Notification provider.")
    item_id: str = Field(
        min_length=1,
        max_length=NoticeLimit.ITEM_ID,
        pattern=r"^[^\x00]+$",
        description="Provider item identifier.",
    )


@validated_dataclass(frozen=True)
class InlineNotice:
    kind: DestinationKind = VariantTag(DestinationKind.INLINE).defaulted("Identifies the DestinationKind variant.")


@validated_dataclass(frozen=True)
class NoticeLink:
    href: str = Field(pattern=r"^#/[^/\\\s][^\\\s]*$")
    kind: DestinationKind = VariantTag(DestinationKind.LINK).defaulted("Identifies the DestinationKind variant.")


class RequestStatus(StrEnum):
    PENDING = "pending"
    CLOSED = "closed"


@validated_dataclass(frozen=True)
class Information:
    kind: WorkKind = VariantTag(WorkKind.INFORMATION).defaulted("Identifies the WorkKind variant.")


@validated_dataclass(frozen=True)
class RequestWork:
    state: RequestStatus
    expires_at: datetime
    kind: WorkKind = VariantTag(WorkKind.REQUEST).defaulted("Identifies the WorkKind variant.")


@dataclass(frozen=True)
class NotificationEntry:
    key: NoticeKey
    title: str
    description: str
    created_at: datetime
    work: Information | RequestWork
    destination: InlineNotice | NoticeLink


@dataclass(frozen=True)
class BulletinContent:
    title: str
    description: str
    destination: InlineNotice | NoticeLink


@dataclass(frozen=True)
class Bulletin:
    id: str
    content: BulletinContent
    created_at: datetime


@dataclass(frozen=True)
class ReadTransition:
    key: NoticeKey
    read: bool
    changed_at: datetime


@dataclass(frozen=True)
class Delivery:
    cursor: str
    key: NoticeKey


@dataclass(frozen=True)
class AfterReviewItem:
    item_id: str


@dataclass(frozen=True)
class ReviewWindow:
    item_ids: tuple[str, ...]
    unread_ids: tuple[str, ...]
    as_of: datetime


@dataclass(frozen=True)
class ReviewSummary:
    pending_count: int
    unread_count: int
