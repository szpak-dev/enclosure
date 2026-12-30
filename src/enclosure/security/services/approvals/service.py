from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from uuid import uuid7

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from wireup import injectable

from ....shared.contracts.guidance import (
    GuidanceChange,
    GuidanceImpact,
    GuidanceOperation,
    GuidancePreview,
    GuidanceProposal,
)
from ....shared.contracts.operating import OperatingContractUpdatePolicy
from ....shared.siren.service import SirenConfigurationService
from ...errors import ApprovalReason, ApprovalResolutionError
from ...operations import ApprovalOperation
from ..actors import Actor, ActorKind, AuthenticationMethod
from ..enforcement.model import ApprovalRequiredAuthorization, AuthorizationDecision, AuthorizedExecution
from ..policies import OperationIntent
from .model import ApprovalDecisionKind, ApprovalRequirement, ApprovalScope, ApprovalView
from .repository import ApprovalRepository


@injectable
@dataclass(frozen=True)
class ApprovalService:
    repository: ApprovalRepository
    navigation: SirenConfigurationService

    def authorize(self, actor: Actor, intent: OperationIntent) -> AuthorizationDecision:
        now = timezone.now()
        scope = self.scope(actor, intent)
        if self.repository.consume_approved(scope, intent.execution_id, now):
            return AuthorizedExecution(
                execution_id=intent.execution_id,
                reason_code=ApprovalReason.CONSUMED,
            )
        requirement = self.requirement(intent, scope)
        return ApprovalRequiredAuthorization(
            execution_id=intent.execution_id,
            reason_code=ApprovalReason.DESTRUCTIVE,
            approval_request_id=requirement.request_id,
            expires_at=requirement.expires_at,
        )

    def requirement(self, intent: OperationIntent, scope: ApprovalScope) -> ApprovalRequirement:
        now = timezone.now()
        pending = self.repository.pending(scope, now)
        if pending:
            return ApprovalRequirement(request_id=pending[0].id, expires_at=pending[0].expires_at)
        expires_at = now + timedelta(seconds=settings.SECURITY_APPROVAL_TTL_SECONDS)
        request = self.repository.create_request(
            scope=scope,
            correlation_id=intent.correlation_id,
            requested_at=now,
            expires_at=expires_at,
        )
        return ApprovalRequirement(request_id=request.id, expires_at=request.expires_at)

    def approve(self, request_id: str, actor: Actor) -> ApprovalView:
        return self.resolve(request_id, actor, ApprovalDecisionKind.APPROVED)

    def reject(self, request_id: str, actor: Actor) -> ApprovalView:
        return self.resolve(request_id, actor, ApprovalDecisionKind.REJECTED)

    def resolve(self, request_id: str, actor: Actor, decision: ApprovalDecisionKind) -> ApprovalView:
        if self.repository.has_review(request_id):
            if decision == ApprovalDecisionKind.APPROVED:
                raise ApprovalResolutionError("Use the human guidance review and confirm the exact scope.")
            if actor.authentication_method != AuthenticationMethod.SESSION or actor.kind != ActorKind.HUMAN:
                raise ApprovalResolutionError("A signed-in human must decide a guidance review.")
        now = timezone.now()
        self.repository.resolve(request_id, decision, actor.id, now)
        return self.view(request_id)

    def get(self, request_id: str) -> ApprovalView:
        return self.view(request_id)

    def view(self, request_id: str) -> ApprovalView:
        request = self.repository.get(request_id)
        return ApprovalView(
            id=request.id,
            actor_id=request.actor_id,
            actor_kind=request.actor_kind,
            operation_id=request.operation_id,
            target=request.target,
            payload_digest=request.payload_digest,
            correlation_id=request.correlation_id,
            requested_at=request.requested_at,
            expires_at=request.expires_at,
            state=self.repository.state(request_id),
        )

    def scope(self, actor: Actor, intent: OperationIntent) -> ApprovalScope:
        return ApprovalScope(
            actor_id=actor.id,
            actor_kind=actor.kind.value,
            operation_id=intent.operation_id,
            target=intent.target,
            payload_digest=intent.payload_digest,
        )

    @transaction.atomic
    def request_review(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> ApprovalRequirement:
        now = timezone.now()
        scope = self.review_scope(actor, change, impact)
        if change.operation == GuidanceOperation.SCHEMA:
            existing = self.repository.open_review(scope, now)
            if existing:
                return ApprovalRequirement(request_id=existing[0].id, expires_at=existing[0].expires_at)
        request = self.repository.create_request(
            scope,
            str(uuid7()),
            now,
            now + timedelta(seconds=settings.SECURITY_APPROVAL_TTL_SECONDS),
        )
        self.repository.attach_review(
            request.id,
            GuidanceProposal(
                change=change,
                impact=impact,
                receipt=request.id,
                requires_approval=self.requires_review(change, impact),
            ),
        )
        return ApprovalRequirement(request_id=request.id, expires_at=request.expires_at)

    def requires_review(self, change: GuidanceChange, impact: GuidanceImpact) -> bool:
        return (
            len(impact.projects) > 1
            or change.operation == OperatingContractUpdatePolicy.FOLLOW_LATEST
            or any(binding.update_policy == OperatingContractUpdatePolicy.FOLLOW_LATEST for binding in impact.bindings)
            or (
                change.operation
                in (
                    GuidanceOperation.UPDATE,
                    GuidanceOperation.RESTORE,
                    GuidanceOperation.DELETE,
                    GuidanceOperation.SCHEMA,
                )
                and impact.has_authority()
            )
        )

    def read_review(self, request_id: str, actor: Actor) -> GuidancePreview:
        request = self.repository.get(request_id)
        if request.actor_id != actor.id or request.actor_kind != actor.kind.value:
            if actor.authentication_method != AuthenticationMethod.SESSION or actor.kind != ActorKind.HUMAN:
                raise ApprovalResolutionError("A signed-in reviewer is required.")
        proposal = self.repository.read_review(request_id)
        return GuidancePreview(
            change=proposal.change,
            impact=proposal.impact,
            receipt=proposal.receipt,
            requires_approval=proposal.requires_approval,
            browser=self.navigation.browser_target(ApprovalOperation.READ, approval_request_id=request_id),
        )

    def approve_review(self, request_id: str, actor: Actor, scope_digest: str) -> ApprovalView:
        if actor.authentication_method != AuthenticationMethod.SESSION or actor.kind != ActorKind.HUMAN:
            raise ApprovalResolutionError("Shared changes require a signed-in human reviewer.")
        request = self.repository.get(request_id)
        review = self.repository.read_review(request_id)
        if not review.requires_approval or request.payload_digest != scope_digest:
            raise ApprovalResolutionError("Review the current change and confirm the exact affected projects.")
        self.repository.resolve(request_id, ApprovalDecisionKind.APPROVED, actor.id, timezone.now())
        return self.view(request_id)

    def consume_review(
        self,
        actor: Actor,
        change: GuidanceChange,
        impact: GuidanceImpact,
        receipt: str,
    ) -> None:
        scope = self.review_scope(actor, change, impact)
        if not self.repository.consume_review(receipt, scope, str(uuid7()), timezone.now()):
            raise ApprovalResolutionError("The change, scope or approval is stale. Preview the operation again.")

    def review_scope(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> ApprovalScope:
        return ApprovalScope(
            actor_id=actor.id,
            actor_kind=actor.kind.value,
            operation_id="guidance." + change.operation,
            target=change.target,
            payload_digest=sha256((change.model_dump_json() + impact.model_dump_json()).encode()).hexdigest(),
        )
