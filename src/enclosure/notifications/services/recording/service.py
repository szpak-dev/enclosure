from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.actions import ActionEvent
from ..repository import NotificationsRepository


@injectable
@dataclass(frozen=True)
class EventRecorder:
    repository: NotificationsRepository

    def record_event(self, event: ActionEvent) -> None:
        if event.origin.stores(event.action) and event.recipients:
            self.repository.store_once(event)
