from dataclasses import dataclass
from datetime import datetime

from django.contrib.auth.models import User
from django.db import connection, transaction
from django.db.models import Case, CharField, Count, Exists, F, OuterRef, Q, QuerySet, Value, When
from django.utils import timezone
from wireup import injectable

from ....shared.contracts.actor import ReviewerPermissions
from ....shared.contracts.guidance import GuidanceProposal
from ....shared.contracts.notifications import ReviewSummary, ReviewWindow
from ....shared.contracts.pagination import CursorStart
from ...errors import ApprovalReason, ApprovalResolutionError, SecurityApprovalRequiredError
from ...models import ApprovalConsumption, ApprovalRequest, ApprovalResolution, GuidanceReview, ReviewerAssignment
from ...operations import AuthenticationBackend
from .model import (
    AfterApproval,
    ApprovalDecisionKind,
    ApprovalLimit,
    ApprovalScope,
    ApprovalState,
    ApprovalView,
    AssignedReview,
)
from .repository import ApprovalRepository


@injectable(as_type=ApprovalRepository)
@dataclass(frozen=True)
class DjangoApprovalRepository(ApprovalRepository):
    def lock_scope(self, scope: ApprovalScope) -> None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [scope.model_dump_json()])

    def eligible_reviewers(self) -> QuerySet[User]:
        eligible = User.objects.filter(is_active=True)
        for permission in ReviewerPermissions().required:
            eligible = eligible.filter(
                pk__in=User.objects.with_perm(permission, backend=AuthenticationBackend.PERMISSIONS)
            )
        return eligible

    @transaction.atomic
    def assign_reviewers(self, request_id: str) -> tuple[str, ...]:
        request = ApprovalRequest.objects.select_for_update().get(pk=request_id)
        if request.assignments.exists() or self.state(request_id) != ApprovalState.PENDING:
            return ()
        recipients = tuple(str(pk) for pk in self.eligible_reviewers().values_list("pk", flat=True))
        ReviewerAssignment.objects.bulk_create(
            [ReviewerAssignment(request_id=request_id, recipient_id=uid) for uid in recipients]
        )
        return recipients

    def summary(self, recipient_id: str, window: ReviewWindow) -> ReviewSummary:
        assigned = self.reviews(window.as_of).filter(assignments__recipient_id=recipient_id, pk__in=window.item_ids)
        counts = assigned.aggregate(
            pending=Count("pk", filter=Q(state=ApprovalState.PENDING)),
            unread=Count("pk", filter=Q(pk__in=window.unread_ids)),
        )
        return ReviewSummary(counts["pending"], counts["unread"])

    def pending_assignments(
        self, recipient_id: str, cursor: CursorStart | AfterApproval, now: datetime
    ) -> tuple[AssignedReview, ...]:
        assigned = self.reviews(now).filter(assignments__recipient_id=recipient_id)
        if cursor != CursorStart.FIRST:
            anchor = assigned.get(pk=cursor.request_id)
            assigned = assigned.filter(
                Q(expires_at__gt=anchor.expires_at) | Q(expires_at=anchor.expires_at, pk__gt=anchor.pk)
            )
        rows = assigned.filter(state=ApprovalState.PENDING).order_by("expires_at", "pk")[: ApprovalLimit.PAGE + 1]
        return self.review_rows(rows)

    def assigned(self, recipient_id: str, request_ids: tuple[str, ...], now: datetime) -> tuple[AssignedReview, ...]:
        rows = self.reviews(now).filter(assignments__recipient_id=recipient_id, pk__in=request_ids)
        return self.review_rows(rows)

    def review_rows(self, rows: QuerySet[ApprovalRequest]) -> tuple[AssignedReview, ...]:
        return tuple(
            AssignedReview(request=ApprovalView.model_validate(row, from_attributes=True), guidance=row.guidance)
            for row in rows
        )

    def reviews(self, now: datetime) -> QuerySet[ApprovalRequest]:
        return ApprovalRequest.objects.annotate(
            guidance=Exists(GuidanceReview.objects.filter(request_id=OuterRef("pk"))),
            state=Case(
                When(
                    Q(guidance_review__consumed=True) | Q(resolution__consumption__isnull=False),
                    then=Value(ApprovalState.CONSUMED),
                ),
                When(resolution__isnull=False, then=F("resolution__decision")),
                When(expires_at__lte=now, then=Value(ApprovalState.EXPIRED)),
                default=Value(ApprovalState.PENDING),
                output_field=CharField(),
            ),
        )

    def is_assigned(self, recipient_id: str, request_id: str) -> bool:
        return ReviewerAssignment.objects.filter(
            request_id=request_id, recipient_id=recipient_id, recipient__is_active=True
        ).exists()

    def get(self, request_id: str) -> ApprovalRequest:
        return ApprovalRequest.objects.get(pk=request_id)

    def open_review(self, scope: ApprovalScope, now: datetime) -> tuple[ApprovalRequest, ...]:
        return tuple(
            ApprovalRequest.objects.filter(
                actor_id=scope.actor_id,
                actor_kind=scope.actor_kind,
                operation_id=scope.operation_id,
                target=scope.target,
                payload_digest=scope.payload_digest,
                expires_at__gt=now,
                guidance_review__consumed=False,
            )
            .exclude(resolution__decision=ApprovalDecisionKind.REJECTED)
            .order_by("-requested_at")[:1]
        )

    def pending(self, scope: ApprovalScope, now: datetime) -> tuple[ApprovalRequest, ...]:
        return tuple(
            ApprovalRequest.objects.filter(
                actor_id=scope.actor_id,
                actor_kind=scope.actor_kind,
                operation_id=scope.operation_id,
                target=scope.target,
                payload_digest=scope.payload_digest,
                expires_at__gt=now,
                resolution__isnull=True,
            ).order_by("requested_at")[:1]
        )

    def create_request(
        self,
        scope: ApprovalScope,
        correlation_id: str,
        requested_at: datetime,
        expires_at: datetime,
    ) -> ApprovalRequest:
        return ApprovalRequest.objects.create(
            actor_id=scope.actor_id,
            actor_kind=scope.actor_kind,
            operation_id=scope.operation_id,
            target=scope.target,
            payload_digest=scope.payload_digest,
            correlation_id=correlation_id,
            requested_at=requested_at,
            expires_at=expires_at,
        )

    def state(self, request_id: str) -> ApprovalState | ApprovalDecisionKind:
        row = self.reviews(timezone.now()).get(pk=request_id)
        return ApprovalView.model_validate(row, from_attributes=True).state

    @transaction.atomic
    def resolve(
        self,
        request_id: str,
        decision: ApprovalDecisionKind,
        decider_actor_id: str,
        decided_at: datetime,
    ) -> ApprovalResolution:
        self.lock_scope(ApprovalScope.model_validate(self.get(request_id), from_attributes=True))
        requests = tuple(
            ApprovalRequest.objects.select_for_update(of=("self",)).filter(
                pk=request_id,
                expires_at__gt=decided_at,
                resolution__isnull=True,
            )[:1]
        )
        ReviewerAssignment.objects.select_related("recipient").select_for_update().get(
            request_id=request_id, recipient_id=decider_actor_id
        )
        self.eligible_reviewers().get(pk=decider_actor_id)
        if (
            not requests
            or requests[0].expires_at <= timezone.now()
            or ApprovalResolution.objects.filter(request_id=request_id).exists()
        ):
            raise ApprovalResolutionError("The approval request is expired or already resolved.")
        if GuidanceReview.objects.filter(request_id=request_id, consumed=True).exists():
            raise ApprovalResolutionError("This review was already consumed.")
        return ApprovalResolution.objects.create(
            request=requests[0],
            decision=decision.value,
            decider_actor_id=decider_actor_id,
            decided_at=decided_at,
        )

    @transaction.atomic
    def consume_approved(self, scope: ApprovalScope, execution_id: str, now: datetime) -> bool:
        resolutions: QuerySet[ApprovalResolution] = (
            ApprovalResolution.objects.select_for_update(of=("self",))
            .filter(
                request__guidance_review__isnull=True,
                request__actor_id=scope.actor_id,
                request__actor_kind=scope.actor_kind,
                request__operation_id=scope.operation_id,
                request__target=scope.target,
                request__payload_digest=scope.payload_digest,
                request__expires_at__gt=now,
                decision=ApprovalDecisionKind.APPROVED.value,
                consumption__isnull=True,
            )
            .order_by("decided_at")
        )
        approved = tuple(resolutions[:1])
        if not approved or ApprovalConsumption.objects.filter(resolution=approved[0]).exists():
            return False
        ApprovalConsumption.objects.create(
            resolution=approved[0],
            execution_id=execution_id,
            consumed_at=now,
        )
        return True

    def attach_review(self, request_id: str, review: GuidanceProposal) -> None:
        GuidanceReview.objects.create(request_id=request_id, preview=review.model_dump(mode="json"))

    def has_review(self, request_id: str) -> bool:
        return GuidanceReview.objects.filter(request_id=request_id).exists()

    def read_review(self, request_id: str) -> GuidanceProposal:
        return GuidanceProposal.model_validate(GuidanceReview.objects.get(request_id=request_id).preview)

    @transaction.atomic
    def consume_review(self, request_id: str, scope: ApprovalScope, execution_id: str, now: datetime) -> bool:
        requests = (
            ApprovalRequest.objects.select_for_update()
            .select_related("guidance_review")
            .filter(
                pk=request_id,
                actor_id=scope.actor_id,
                actor_kind=scope.actor_kind,
                operation_id=scope.operation_id,
                target=scope.target,
                payload_digest=scope.payload_digest,
                expires_at__gt=now,
                guidance_review__consumed=False,
            )
        )
        request = requests.first()
        if request is None:
            return False
        review = request.guidance_review
        resolution = ApprovalResolution.objects.filter(request=request).first()
        if resolution is not None and resolution.decision == ApprovalDecisionKind.REJECTED:
            raise ApprovalResolutionError("This change was rejected.")
        if GuidanceProposal.model_validate(review.preview).requires_approval:
            if resolution is None:
                raise SecurityApprovalRequiredError(
                    execution_id,
                    ApprovalReason.SHARED,
                    request_id,
                    request.expires_at,
                )
            ApprovalConsumption.objects.create(resolution=resolution, execution_id=execution_id, consumed_at=now)
        review.consumed = True
        review.save(update_fields=("consumed",))
        return True
