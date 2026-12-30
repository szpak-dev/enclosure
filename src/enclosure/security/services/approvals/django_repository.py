from dataclasses import dataclass
from datetime import datetime

from django.db import transaction
from django.db.models import QuerySet
from wireup import injectable

from ....shared.contracts.guidance import GuidanceProposal
from ...errors import ApprovalReason, ApprovalResolutionError, SecurityApprovalRequiredError
from ...models import ApprovalConsumption, ApprovalRequest, ApprovalResolution, GuidanceReview
from .model import ApprovalDecisionKind, ApprovalScope, ApprovalState
from .repository import ApprovalRepository


@injectable(as_type=ApprovalRepository)
@dataclass(frozen=True)
class DjangoApprovalRepository(ApprovalRepository):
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
        if GuidanceReview.objects.filter(request_id=request_id, consumed=True).exists():
            return ApprovalState.CONSUMED
        resolutions = tuple(ApprovalResolution.objects.filter(request_id=request_id).values_list("decision", flat=True))
        return ApprovalState.PENDING if not resolutions else ApprovalDecisionKind(resolutions[0])

    @transaction.atomic
    def resolve(
        self,
        request_id: str,
        decision: ApprovalDecisionKind,
        decider_actor_id: str,
        decided_at: datetime,
    ) -> ApprovalResolution:
        requests = tuple(
            ApprovalRequest.objects.select_for_update(of=("self",)).filter(
                pk=request_id,
                expires_at__gt=decided_at,
                resolution__isnull=True,
            )[:1]
        )
        if not requests:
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
        if not approved:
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
