from abc import ABC, abstractmethod
from datetime import datetime

from ....shared.contracts.guidance import GuidanceProposal
from ....shared.contracts.notifications import ReviewSummary, ReviewWindow
from ....shared.contracts.pagination import CursorStart
from ...models import ApprovalRequest, ApprovalResolution
from .model import AfterApproval, ApprovalDecisionKind, ApprovalScope, ApprovalState, AssignedReview


class ApprovalRepository(ABC):
    @abstractmethod
    def lock_scope(self, scope: ApprovalScope) -> None:
        raise NotImplementedError

    @abstractmethod
    def summary(self, recipient_id: str, window: ReviewWindow) -> ReviewSummary:
        raise NotImplementedError

    @abstractmethod
    def assign_reviewers(self, request_id: str) -> tuple[str, ...]:
        raise NotImplementedError

    @abstractmethod
    def pending_assignments(
        self, recipient_id: str, cursor: CursorStart | AfterApproval, now: datetime
    ) -> tuple[AssignedReview, ...]:
        raise NotImplementedError

    @abstractmethod
    def assigned(self, recipient_id: str, request_ids: tuple[str, ...], now: datetime) -> tuple[AssignedReview, ...]:
        raise NotImplementedError

    @abstractmethod
    def is_assigned(self, recipient_id: str, request_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def get(self, request_id: str) -> ApprovalRequest:
        raise NotImplementedError

    @abstractmethod
    def open_review(self, scope: ApprovalScope, now: datetime) -> tuple[ApprovalRequest, ...]:
        raise NotImplementedError

    @abstractmethod
    def pending(self, scope: ApprovalScope, now: datetime) -> tuple[ApprovalRequest, ...]:
        raise NotImplementedError

    @abstractmethod
    def create_request(
        self,
        scope: ApprovalScope,
        correlation_id: str,
        requested_at: datetime,
        expires_at: datetime,
    ) -> ApprovalRequest:
        raise NotImplementedError

    @abstractmethod
    def state(self, request_id: str) -> ApprovalState | ApprovalDecisionKind:
        raise NotImplementedError

    @abstractmethod
    def resolve(
        self,
        request_id: str,
        decision: ApprovalDecisionKind,
        decider_actor_id: str,
        decided_at: datetime,
    ) -> ApprovalResolution:
        raise NotImplementedError

    @abstractmethod
    def consume_approved(self, scope: ApprovalScope, execution_id: str, now: datetime) -> bool:
        raise NotImplementedError

    @abstractmethod
    def attach_review(self, request_id: str, review: GuidanceProposal) -> None:
        raise NotImplementedError

    @abstractmethod
    def has_review(self, request_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def read_review(self, request_id: str) -> GuidanceProposal:
        raise NotImplementedError

    @abstractmethod
    def consume_review(self, request_id: str, scope: ApprovalScope, execution_id: str, now: datetime) -> bool:
        raise NotImplementedError
