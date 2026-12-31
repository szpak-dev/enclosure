from dataclasses import dataclass
from datetime import datetime, timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F, OuterRef, Q, QuerySet, Subquery, Window
from django.db.models.functions import RowNumber
from wireup import injectable

from ...shared.contracts.actions import ActionEvent, AudienceChange
from ...shared.contracts.notifications import (
    Bulletin,
    Delivery,
    NoticeKey,
    NoticeProvider,
    NoticeWindow,
    ReadTransition,
)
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
        stored, created = StoredEvent.objects.select_for_update().get_or_create(
            app_label=event.origin.app_label,
            action=event.action,
            event_id=event.event_id,
            defaults={
                "id": candidate.id,
                "original_recipients": sorted(audience),
                "occurred_at": event.occurred_at,
                "source": key.source,
                "item_id": key.item_id,
            },
        )
        if not created:
            if stored.occurred_at != event.occurred_at or stored.content() != event.content:
                raise ConflictingEvent("An event identity was reused with different content.")
            if audience == frozenset(stored.original_recipients):
                return
            if event.audience_change != AudienceChange.REASSIGN or key.source == NoticeProvider.INFORMATION:
                raise ConflictingEvent("An event identity was reused with different recipients.")
            cohort = sorted(audience)
            if cohort in stored.replacement_audiences:
                return
            if stored.deliveries.exists() or any(
                audience.intersection(previous)
                for previous in [stored.original_recipients, *stored.replacement_audiences]
            ):
                raise ConflictingEvent("A replacement requires a new audience and no remaining deliveries.")
            stored.replacement_audiences.append(cohort)
            stored.save(update_fields=("replacement_audiences",))
        else:
            stored.save_content(event.content)
        NoticeDelivery.objects.bulk_create(
            [NoticeDelivery(event=stored, recipient_id=recipient) for recipient in audience]
        )

    def delivered(self, recipient_id: str, window: NoticeWindow) -> tuple[Delivery, ...]:
        events = StoredEvent.objects.filter(deliveries__recipient_id=recipient_id)
        if window.after:
            anchor = events.get(pk=window.after)
            events = events.filter(
                Q(occurred_at__lt=anchor.occurred_at) | Q(occurred_at=anchor.occurred_at, pk__lt=anchor.pk)
            )
        rows = events.order_by("-occurred_at", "-pk").values_list("pk", "source", "item_id")[: window.limit]
        return tuple(Delivery(cursor, NoticeKey(source, item_id)) for cursor, source, item_id in rows)

    def unread(self, recipient_id: str, source: NoticeProvider) -> QuerySet[StoredEvent]:
        latest = NoticeTransition.objects.filter(
            recipient_id=recipient_id, source=source, item_id=OuterRef("item_id")
        ).order_by("-changed_at", "-id")
        return (
            StoredEvent.objects.filter(source=source, deliveries__recipient_id=recipient_id)
            .alias(last_read=Subquery(latest.values("read")[:1]))
            .exclude(last_read=True, last_read__isnull=False)
        )

    def information_unread(self, recipient_id: str) -> int:
        return self.unread(recipient_id, NoticeProvider.INFORMATION).count()

    def unread_ids(self, recipient_id: str, source: NoticeProvider) -> tuple[str, ...]:
        return tuple(self.unread(recipient_id, source).values_list("item_id", flat=True))

    def count_delivered(self, recipient_id: str, source: NoticeProvider, item_ids: tuple[str, ...]) -> int:
        return StoredEvent.objects.filter(
            source=source, deliveries__recipient_id=recipient_id, item_id__in=item_ids
        ).count()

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
