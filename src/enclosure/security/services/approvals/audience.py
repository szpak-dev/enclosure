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
)
from ....shared.http.operations import ApprovalOperation
from ....shared.siren.service import SirenConfigurationService
from ...operations import ReviewAction, SecurityOrigin
from ..actors import Actor
from .decisions import DecisionPolicy
from .model import ApprovalState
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
            NoticeKey(NoticeProvider.APPROVALS, request_id),
            audience_change,
        ).emit()

    def summary(self, actor: Actor, unread_ids: tuple[str, ...]) -> ReviewSummary:
        if not self.decisions.can_review(actor):
            return ReviewSummary((), 0)
        return self.repository.summary(actor.id, unread_ids, timezone.now())

    def entries(self, actor: Actor, keys: tuple[NoticeKey, ...]) -> tuple[NotificationEntry, ...]:
        self.decisions.require_session(actor)
        if not self.decisions.can_review(actor):
            return ()
        result: list[NotificationEntry] = []
        for review in self.repository.assigned(actor.id, tuple(key.item_id for key in keys), timezone.now()):
            request = review.request
            destination = self.navigation.browser_target(
                ApprovalOperation.READ if review.guidance else ApprovalOperation.REQUEST, approval_request_id=request.id
            )
            result.append(
                NotificationEntry(
                    NoticeKey(NoticeProvider.APPROVALS, request.id),
                    "Review guidance change" if review.guidance else "Review destructive operation",
                    f"{request.actor_id} requested {request.operation_id} on {request.target}",
                    request.requested_at,
                    RequestWork(
                        RequestStatus.PENDING if request.state == ApprovalState.PENDING else RequestStatus.CLOSED,
                        request.expires_at,
                    ),
                    NoticeLink(destination),
                )
            )
        return tuple(result)

    def get(self, actor: Actor, key: NoticeKey) -> NotificationEntry:
        entries = self.entries(actor, (key,))
        if not entries:
            raise ObjectDoesNotExist
        return entries[0]
