from dataclasses import dataclass

from django.core.exceptions import ObjectDoesNotExist
from wireup import injectable

from ....shared.contracts.actor import ActorPermission
from ...errors import SecurityAuthenticationError
from ...operations import SessionReason
from ..actors import Actor, ActorKind, AuthenticationMethod
from .repository import ApprovalRepository


@injectable
@dataclass(frozen=True)
class DecisionPolicy:
    repository: ApprovalRepository

    def is_session(self, actor: Actor) -> bool:
        return actor.kind == ActorKind.HUMAN and actor.authentication_method == AuthenticationMethod.SESSION

    def can_review(self, actor: Actor) -> bool:
        return self.is_session(actor) and (
            ActorPermission.ALL in actor.permissions or ActorPermission.APPROVE in actor.permissions
        )

    def require_session(self, actor: Actor) -> None:
        if not self.is_session(actor):
            raise SecurityAuthenticationError(SessionReason.REQUIRED)

    def require_reviewer(self, actor: Actor) -> None:
        self.require_session(actor)
        if not self.can_review(actor):
            raise ObjectDoesNotExist

    def require_assignment(self, actor: Actor, request_id: str) -> None:
        self.require_reviewer(actor)
        if not self.repository.is_assigned(actor.id, request_id):
            raise ObjectDoesNotExist
