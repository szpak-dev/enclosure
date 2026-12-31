from functools import singledispatchmethod

from django.conf import settings
from django.db import models

from ..shared.contracts.notifications import (
    Bulletin,
    BulletinContent,
    DestinationKind,
    InlineNotice,
    NoticeKey,
    NoticeLimit,
    NoticeLink,
    NoticeProvider,
)
from ..shared.models import ShortUUIDModel


class StoredEvent(ShortUUIDModel):
    app_label = models.CharField(max_length=100)
    action = models.CharField(max_length=128)
    event_id = models.CharField(max_length=255)
    original_recipients = models.JSONField(default=list, editable=False)
    replacement_audiences = models.JSONField(default=list, editable=False)
    occurred_at = models.DateTimeField()
    source = models.CharField(max_length=100)
    item_id = models.CharField(max_length=NoticeLimit.ITEM_ID)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("app_label", "action", "event_id"), name="unique_notification_occurrence"),
            models.UniqueConstraint(fields=("source", "item_id"), name="unique_notification_item"),
        ]

    @singledispatchmethod
    def identify(self, content: NoticeKey | BulletinContent) -> NoticeKey:
        raise TypeError("Unsupported notification content")

    @identify.register
    def request_key(self, content: NoticeKey) -> NoticeKey:
        return content

    @identify.register
    def message_key(self, content: BulletinContent) -> NoticeKey:
        return NoticeKey(source=NoticeProvider.INFORMATION, item_id=self.id)

    @singledispatchmethod
    def save_content(self, content: NoticeKey | BulletinContent) -> None:
        raise TypeError("Unsupported notification content")

    @save_content.register
    def save_reference(self, content: NoticeKey) -> None:
        if content.source == NoticeProvider.INFORMATION:
            raise ValueError("Information requires bulletin content")

    @save_content.register
    def save_message(self, content: BulletinContent) -> None:
        message = BulletinMessage.objects.create(id=self, title=content.title, description=content.description)
        if content.destination.kind == DestinationKind.LINK:
            BulletinLink.objects.create(message=message, href=content.destination.href)

    def content(self) -> BulletinContent | NoticeKey:
        if self.source == NoticeProvider.INFORMATION:
            return self.message.value().content
        return NoticeKey(source=self.source, item_id=self.item_id)


class NoticeDelivery(ShortUUIDModel):
    event = models.ForeignKey(StoredEvent, on_delete=models.CASCADE, related_name="deliveries")
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("recipient", "event"), name="unique_notice_delivery")]


class BulletinMessage(models.Model):
    id = models.OneToOneField(StoredEvent, primary_key=True, on_delete=models.CASCADE, related_name="message")
    title = models.CharField(max_length=255)
    description = models.TextField()

    def value(self) -> Bulletin:
        destination: InlineNotice | NoticeLink
        try:
            destination = NoticeLink(self.link.href)
        except BulletinLink.DoesNotExist:
            destination = InlineNotice()
        return Bulletin(self.pk, BulletinContent(self.title, self.description, destination), self.id.occurred_at)


class BulletinLink(models.Model):
    message = models.OneToOneField(BulletinMessage, on_delete=models.CASCADE, related_name="link", primary_key=True)
    href = models.TextField()


class NoticeTransition(ShortUUIDModel):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    source = models.CharField(max_length=100)
    item_id = models.CharField(max_length=NoticeLimit.ITEM_ID)
    read = models.BooleanField()
    changed_at = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(fields=("recipient", "source", "item_id", "-changed_at", "-id"), name="notice_latest_idx")
        ]
