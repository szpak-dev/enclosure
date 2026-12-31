from django.apps import AppConfig
from modwire_hex.django import DjangoRequest

from ..shared.contracts.actions import ActionEvent


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "enclosure.notifications"

    def ready(self) -> None:
        from .adapters.signals import ActionReceiver
        from .services.adapter.inbound.action_event_adapter import ActionEventAdapter

        with DjangoRequest.enter_scope() as scope:
            listener: ActionEventAdapter = scope.get(ActionEventAdapter)
            receiver = ActionReceiver(listener)
        ActionEvent.occurred.connect(
            receiver.receive, sender=ActionEvent, weak=False, dispatch_uid=receiver.receive.__qualname__
        )
