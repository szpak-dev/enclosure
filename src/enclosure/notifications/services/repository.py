from dataclasses import dataclass
from datetime import datetime, timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F, Window
from django.db.models.functions import RowNumber
from wireup import injectable

from ...shared.contracts.actions import ActionEvent
from ...shared.contracts.notifications import Bulletin, NoticeKey, NoticeWindow, ReadTransition
from ..errors import ConflictingEvent, NotificationUnavailable
from ..models import BulletinMessage, NoticeDelivery, NoticeTransition, StoredEvent


@injectable
@dataclass(frozen=True)
class NotificationsRepository:
    @transaction.atomic
    def store_once(self, event: ActionEvent) -> None:
        audience = frozenset(event.recipients)
        candidate = StoredEvent()
        key = candidate.identify(event.content)
        stored, created = StoredEvent.objects.get_or_create(
            app_label=event.origin.app_label,
            action=event.action,
            event_id=event.event_id,
            defaults={
                "id": candidate.id,
                "occurred_at": event.occurred_at,
                "source": key.source,
                "item_id": key.item_id,
            },
        )
        if not created:
            original = frozenset(str(item.recipient_id) for item in stored.deliveries.all())
            if original != audience or stored.occurred_at != event.occurred_at or stored.content() != event.content:
                raise ConflictingEvent("An event identity was reused with different content or recipients.")
            return
        stored.save_content(event.content)
        NoticeDelivery.objects.bulk_create(
            [NoticeDelivery(event=stored, recipient_id=recipient) for recipient in audience]
        )

    def delivered(self, recipient_id: str, window: NoticeWindow) -> tuple[NoticeKey, ...]:
        events = StoredEvent.objects.filter(deliveries__recipient_id=recipient_id).order_by(
            "-occurred_at", "source", "item_id"
        )
        return tuple(NoticeKey(row.source, row.item_id) for row in events[window.offset : window.offset + window.limit])

    def require_delivery(self, recipient_id: str, key: NoticeKey) -> None:
        if not NoticeDelivery.objects.filter(
            recipient_id=recipient_id, event__source=key.source, event__item_id=key.item_id
        ).exists():
            raise NotificationUnavailable

    def bulletins(self, recipient_id: str, keys: tuple[NoticeKey, ...]) -> tuple[Bulletin, ...]:
        rows = BulletinMessage.objects.filter(
            id__deliveries__recipient_id=recipient_id, pk__in=[key.item_id for key in keys]
        ).select_related("id", "link")
        return tuple(row.value() for row in rows)

    def bulletin(self, recipient_id: str, item_id: str) -> Bulletin:
        return (
            BulletinMessage.objects.select_related("id")
            .get(id__deliveries__recipient_id=recipient_id, pk=item_id)
            .value()
        )

    def latest(self, recipient_id: str, keys: tuple[NoticeKey, ...]) -> tuple[ReadTransition, ...]:
        selected = frozenset(keys)
        rows = (
            NoticeTransition.objects.filter(recipient_id=recipient_id, item_id__in=[key.item_id for key in keys])
            .annotate(
                rank=Window(
                    expression=RowNumber(),
                    partition_by=[F("source"), F("item_id")],
                    order_by=[F("changed_at").desc(), F("id").desc()],
                )
            )
            .filter(rank=1)
        )
        return tuple(
            ReadTransition(key, row.read, row.changed_at)
            for row in rows
            if (key := NoticeKey(row.source, row.item_id)) in selected
        )

    def lock_recipient(self, recipient_id: str) -> None:
        User.objects.select_for_update().get(pk=recipient_id)

    @transaction.atomic
    def transition(self, recipient_id: str, keys: tuple[NoticeKey, ...], read: bool, changed_at: datetime) -> None:
        previous = {item.key: item for item in self.latest(recipient_id, keys)}
        NoticeTransition.objects.bulk_create(
            [
                NoticeTransition(
                    recipient_id=recipient_id,
                    source=key.source,
                    item_id=key.item_id,
                    read=read,
                    changed_at=max(changed_at, previous[key].changed_at + timedelta(microseconds=1))
                    if key in previous
                    else changed_at,
                )
                for key in dict.fromkeys(keys)
                if (previous[key].read if key in previous else False) != read
            ]
        )
