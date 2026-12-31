from abc import ABC, abstractmethod

from ....shared.contracts.actor import Actor
from ....shared.contracts.notifications import NoticeKey, NoticeProvider, NotificationEntry
from ..inbox.model import InboxSummary


class NotificationSource(ABC):
    @abstractmethod
    def summary(self, actor: Actor) -> InboxSummary:
        raise NotImplementedError

    @abstractmethod
    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        raise NotImplementedError

    @abstractmethod
    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        raise NotImplementedError

    @abstractmethod
    def source(self) -> NoticeProvider:
        raise NotImplementedError
