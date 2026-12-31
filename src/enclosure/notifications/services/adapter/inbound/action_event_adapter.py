from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.actions import ActionEvent
from ...facade import NotificationsService


@injectable
@dataclass(frozen=True)
class ActionEventAdapter:
    notifications: NotificationsService

    def receive(self, event: ActionEvent) -> None:
        self.notifications.record_event(event)
