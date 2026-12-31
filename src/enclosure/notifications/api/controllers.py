from typing import Annotated

from django.http import HttpRequest
from modwire_hex.django import DjangoRequest
from ninja import Body, Query
from ninja_extra import ControllerBase, api_controller, http_get, route
from sirenity import SirenSourceInput, siren_pagination

from ...shared.contracts.actor import Actor
from ...shared.contracts.notifications import NoticeKey
from ...shared.http.authentication import RequestIdentity
from ...shared.http.operations import InboxOperation, OperationAudience
from ...shared.http.permissions import PersonalPermission
from ..services.facade import InboxFilter, InboxItem, InboxPage, InboxQuery, InboxSummary, NotificationsService
from . import schemas


@api_controller(
    "/notifications", tags=["Notifications", OperationAudience.BROWSER.value], permissions=[PersonalPermission]
)
class NotificationsController(ControllerBase):
    def actor(self, request: HttpRequest) -> Actor:
        return DjangoRequest.resolve(request, RequestIdentity).bound_actor(request)

    @siren_pagination(
        http_get,
        "",
        response=InboxPage,
        continuation={"offset": "next_offset"},
        source_inputs={
            "filter": SirenSourceInput(location="query", name="filter"),
            "limit": SirenSourceInput(location="query", name="limit"),
        },
        item_follow_ups={},
        status=200,
        operation_id=InboxOperation.FIND.value,
        description="Read a filtered page of current personal deliveries.",
        summary="List notifications",
    )
    def find(
        self,
        request: HttpRequest,
        query: Query[schemas.FindNotifications],
        filter: Annotated[InboxFilter, Query(description="Which delivered items to show.")],
    ) -> InboxPage:
        return DjangoRequest.resolve(request, NotificationsService).find(
            self.actor(request), InboxQuery(filter, query.offset, query.limit)
        )

    @route.get(
        "/summary",
        response=InboxSummary,
        operation_id=InboxOperation.SUMMARY.value,
        url_name=InboxOperation.SUMMARY.value,
        description="Count visible pending requests separately from unread notices.",
        summary="Get pending and unread counts",
    )
    def summary(self, request: HttpRequest) -> InboxSummary:
        return DjangoRequest.resolve(request, NotificationsService).summary(self.actor(request))

    @route.post(
        "/read-all",
        response=InboxSummary,
        operation_id=InboxOperation.READ_ALL.value,
        description="Record read transitions for visible unread items in this session.",
        summary="Mark all visible items read",
    )
    def mark_all_read(self, request: HttpRequest) -> InboxSummary:
        return DjangoRequest.resolve(request, NotificationsService).mark_all_read(self.actor(request))

    @route.get(
        "/item",
        response=InboxItem,
        operation_id=InboxOperation.GET.value,
        description="Read one accessible delivery without recording a read transition.",
        summary="Get a notification",
    )
    def get(
        self,
        request: HttpRequest,
        source: Annotated[str, Query(description="Notification provider.")],
        item_id: Annotated[str, Query(description="Provider item identifier.")],
    ) -> InboxItem:
        return DjangoRequest.resolve(request, NotificationsService).get(self.actor(request), NoticeKey(source, item_id))

    @route.post(
        "/read",
        response=InboxItem,
        operation_id=InboxOperation.READ.value,
        description="Record a read time for this recipient if unread.",
        summary="Mark read",
    )
    def mark_read(
        self,
        request: HttpRequest,
        body: Body[NoticeKey],
    ) -> InboxItem:
        return DjangoRequest.resolve(request, NotificationsService).mark_read(self.actor(request), body)

    @route.post(
        "/unread",
        response=InboxItem,
        operation_id=InboxOperation.UNREAD.value,
        description="Make a notification unread without removing read history.",
        summary="Mark unread",
    )
    def mark_unread(
        self,
        request: HttpRequest,
        body: Body[NoticeKey],
    ) -> InboxItem:
        return DjangoRequest.resolve(request, NotificationsService).mark_unread(self.actor(request), body)
