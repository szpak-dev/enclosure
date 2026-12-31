from abc import ABC, abstractmethod

from ....shared.contracts.actor import Actor
from ....shared.contracts.notifications import NoticeKey, NotificationEntry


class NotificationSource(ABC):
    @abstractmethod
    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        raise NotImplementedError

    @abstractmethod
    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        raise NotImplementedError

    @abstractmethod
    def source(self) -> str:
        raise NotImplementedError
