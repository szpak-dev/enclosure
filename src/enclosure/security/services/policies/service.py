from dataclasses import dataclass
from http import HTTPMethod

from wireup import injectable

from ....shared.contracts.actor import ActorPermission
from ...operations import SessionReason
from ..actors import Actor
from ..approvals.decisions import DecisionPolicy
from ..enforcement.model import AuthorizationDecision, AuthorizedExecution, DeniedAuthorization
from .model import OperationClassification, OperationIntent


@injectable
@dataclass(frozen=True)
class PolicyService:
    decisions: DecisionPolicy

    def evaluate(self, actor: Actor, intent: OperationIntent) -> AuthorizationDecision:
        if intent.classification == OperationClassification.PERSONAL:
            self.decisions.require_session(actor)
            return AuthorizedExecution(execution_id=intent.execution_id, reason_code=SessionReason.PERSONAL)
        if intent.classification == OperationClassification.APPROVAL:
            if intent.method == HTTPMethod.GET:
                return AuthorizedExecution(execution_id=intent.execution_id, reason_code=SessionReason.INSPECTION)
            self.decisions.require_session(actor)
        if ActorPermission.ALL in actor.permissions or intent.required_permission in actor.permissions:
            return AuthorizedExecution(execution_id=intent.execution_id, reason_code="permission_granted")
        return DeniedAuthorization(execution_id=intent.execution_id, reason_code="permission_missing")
