from dataclasses import dataclass

from ...shared.contracts.actions import ActionEvent
from ..services.adapter.inbound.action_event_adapter import ActionEventAdapter


@dataclass(frozen=True)
class ActionReceiver:
    listener: ActionEventAdapter

    def receive(self, sender: object, event: ActionEvent, **kwargs: object) -> None:
        self.listener.receive(event)
