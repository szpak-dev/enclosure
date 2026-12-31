from dataclasses import dataclass
from datetime import datetime, timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F, OuterRef, Q, QuerySet, Subquery, Window
from django.db.models.functions import RowNumber
from wireup import injectable

from ...shared.contracts.actions import ActionEvent, AudienceChange
from ...shared.contracts.notifications import (
    AfterReviewItem,
    Bulletin,
    Delivery,
    NoticeKey,
    NoticeLimit,
    NoticeProvider,
    NoticeWindow,
    ReadTransition,
    ReviewWindow,
)
from ...shared.contracts.pagination import CursorStart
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
        if window.after != CursorStart.FIRST:
            anchor = events.get(pk=window.after)
            events = events.filter(
                Q(occurred_at__lt=anchor.occurred_at) | Q(occurred_at=anchor.occurred_at, pk__lt=anchor.pk)
            )
        rows = events.order_by("-occurred_at", "-pk").values_list("pk", "source", "item_id")[: window.limit]
        return tuple(Delivery(cursor, NoticeKey(source=source, item_id=item_id)) for cursor, source, item_id in rows)

    def with_receipts(self, recipient_id: str, source: NoticeProvider) -> QuerySet[StoredEvent]:
        latest = NoticeTransition.objects.filter(
            recipient_id=recipient_id, source=source, item_id=OuterRef("item_id")
        ).order_by("-changed_at", "-id")
        return StoredEvent.objects.filter(source=source, deliveries__recipient_id=recipient_id).annotate(
            last_read=Subquery(latest.values("read")[:1])
        )

    def information_unread(self, recipient_id: str) -> int:
        return (
            self.with_receipts(recipient_id, NoticeProvider.INFORMATION)
            .exclude(last_read=True, last_read__isnull=False)
            .count()
        )

    def review_window(
        self, recipient_id: str, source: NoticeProvider, cursor: CursorStart | AfterReviewItem, as_of: datetime
    ) -> ReviewWindow:
        deliveries = self.with_receipts(recipient_id, source)
        if cursor != CursorStart.FIRST:
            deliveries = deliveries.filter(item_id__gt=cursor.item_id)
        rows = deliveries.order_by("item_id").values_list("item_id", "last_read")[: NoticeLimit.MAXIMUM]
        return ReviewWindow(tuple(key for key, _ in rows), tuple(key for key, read in rows if not read), as_of)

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
            if (key := NoticeKey(source=row.source, item_id=row.item_id)) in selected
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
