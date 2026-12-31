from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar

from django.dispatch import Signal

from .notifications import BulletinContent, NoticeKey


@dataclass(frozen=True)
class ActionOrigin:
    app_label: str
    stored_actions: frozenset[str]

    def stores(self, action: str) -> bool:
        return action in self.stored_actions


@dataclass(frozen=True)
class ActionEvent:
    origin: ActionOrigin
    action: str
    event_id: str
    occurred_at: datetime
    recipients: tuple[str, ...]
    content: BulletinContent | NoticeKey
    occurred: ClassVar[Signal] = Signal()

    def emit(self) -> None:
        self.occurred.send(sender=ActionEvent, event=self)
