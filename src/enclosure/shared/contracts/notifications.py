from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum, StrEnum

from pydantic import Field
from pydantic.dataclasses import dataclass as validated_dataclass


class NoticeLimit(IntEnum):
    DEFAULT = 25
    MAXIMUM = 100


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
    offset: int
    limit: int


@dataclass(frozen=True)
class NoticeKey:
    source: str
    item_id: str


@dataclass(frozen=True)
class InlineNotice:
    kind: str = field(init=False, default=DestinationKind.INLINE)


@validated_dataclass(frozen=True)
class NoticeLink:
    href: str = Field(pattern=r"^#/[^/\\\s][^\\\s]*$")
    kind: str = field(init=False, default=DestinationKind.LINK)


class RequestStatus(StrEnum):
    PENDING = "pending"
    CLOSED = "closed"


@dataclass(frozen=True)
class Information:
    kind: str = field(init=False, default=WorkKind.INFORMATION)


@dataclass(frozen=True)
class RequestWork:
    state: RequestStatus
    expires_at: datetime
    kind: str = field(init=False, default=WorkKind.REQUEST)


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
