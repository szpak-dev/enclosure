from dataclasses import dataclass, field
from datetime import datetime

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.utils import timezone
from wireup import injectable

from ....shared.contracts.actions import ActionEvent, ActionOrigin, AudienceChange
from ....shared.contracts.notifications import (
    NoticeKey,
    NoticeLink,
    NoticeProvider,
    NotificationEntry,
    RequestStatus,
    RequestWork,
    ReviewSummary,
    ReviewWindow,
)
from ....shared.contracts.pagination import CursorStart
from ....shared.http.operations import ApprovalOperation
from ....shared.siren.service import SirenConfigurationService
from ...operations import ReviewAction, SecurityOrigin
from ..actors import Actor
from .decisions import DecisionPolicy
from .model import (
    AfterApproval,
    ApprovalLimit,
    ApprovalState,
    AssignedReview,
    PendingApproval,
    PendingApprovalPage,
)
from .repository import ApprovalRepository


@injectable
@dataclass(frozen=True)
class ReviewAudience:
    repository: ApprovalRepository
    navigation: SirenConfigurationService
    decisions: DecisionPolicy
    origin: ActionOrigin = field(
        init=False,
        default=ActionOrigin(SecurityOrigin.LABEL, frozenset({ReviewAction.OPERATION, ReviewAction.GUIDANCE})),
    )

    def retry_review(self, request_id: str) -> None:
        request = self.repository.get(request_id)
        self.assign(request_id, request.requested_at, True, AudienceChange.REASSIGN)

    @transaction.atomic
    def assign(self, request_id: str, requested_at: datetime, guidance: bool, audience_change: AudienceChange) -> None:
        recipients = self.repository.assign_reviewers(request_id)
        if not recipients:
            return
        ActionEvent(
            self.origin,
            ReviewAction.GUIDANCE if guidance else ReviewAction.OPERATION,
            request_id,
            requested_at,
            recipients,
            NoticeKey(source=NoticeProvider.APPROVALS, item_id=request_id),
            audience_change,
        ).emit()

    def find_pending(self, actor: Actor, cursor: CursorStart | AfterApproval) -> PendingApprovalPage:
        self.decisions.require_reviewer(actor)
        reviews = self.repository.pending_assignments(actor.id, cursor, timezone.now())
        items = tuple(
            PendingApproval(
                id=review.request.id,
                actor_id=review.request.actor_id,
                actor_kind=review.request.actor_kind,
                operation_id=review.request.operation_id,
                target=review.request.target,
                requested_at=review.request.requested_at,
                expires_at=review.request.expires_at,
                browser=self.destination(review),
            )
            for review in reviews[: ApprovalLimit.PAGE]
        )
        more = len(reviews) > ApprovalLimit.PAGE
        start = CursorStart.FIRST if cursor == CursorStart.FIRST else cursor.request_id
        return PendingApprovalPage(
            items=items,
            first_page=cursor == CursorStart.FIRST,
            has_more=more,
            end_cursor=items[-1].id if items else start,
        )

    def destination(self, review: AssignedReview) -> str:
        return self.navigation.browser_target(
            ApprovalOperation.READ if review.guidance else ApprovalOperation.REQUEST,
            approval_request_id=review.request.id,
        )

    def summary(self, actor: Actor, window: ReviewWindow) -> ReviewSummary:
        if not self.decisions.can_review(actor):
            return ReviewSummary(0, 0)
        return self.repository.summary(actor.id, window)

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        self.decisions.require_session(actor)
        if not self.decisions.can_review(actor):
            return ()
        result: list[NotificationEntry] = []
        for review in self.repository.assigned(actor.id, tuple(key.item_id for key in keys), timezone.now()):
            request = review.request
            result.append(
                NotificationEntry(
                    NoticeKey(source=NoticeProvider.APPROVALS, item_id=request.id),
                    "Review guidance change" if review.guidance else "Review destructive operation",
                    f"{request.actor_id} requested {request.operation_id} on {request.target}",
                    request.requested_at,
                    RequestWork(
                        RequestStatus.PENDING if request.state == ApprovalState.PENDING else RequestStatus.CLOSED,
                        request.expires_at,
                    ),
                    NoticeLink(self.destination(review)),
                )
            )
        return tuple(result)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        entries = self.entries(actor, (key,))
        if not entries:
            raise ObjectDoesNotExist
        return entries[0]
