from dataclasses import dataclass
from http import HTTPMethod

from wireup import injectable

from ....shared.contracts.actor import ActorPermission
from ...errors import UnmappedOperationError
from .model import OperationClassification, OperationPolicy


@injectable
@dataclass(frozen=True)
class OperationPolicyRegistry:
    def policy(
        self,
        method: str,
        route: str,
        classification: OperationClassification,
    ) -> OperationPolicy:
        return OperationPolicy(
            method=method,
            route=route,
            operation_id=f"{method} {route}",
            classification=classification,
            required_permission=self.required_permission(classification),
        )

    def classification(self, method: str) -> OperationClassification:
        if method == HTTPMethod.GET:
            return OperationClassification.READ
        if method == HTTPMethod.DELETE:
            return OperationClassification.DESTRUCTIVE
        if method in {HTTPMethod.POST, HTTPMethod.PUT, HTTPMethod.PATCH}:
            return OperationClassification.MUTATION
        raise UnmappedOperationError(method, "unsupported-method")

    def required_permission(self, classification: OperationClassification) -> str:
        return {
            OperationClassification.PERSONAL: ActorPermission.PERSONAL,
            OperationClassification.READ: ActorPermission.READ,
            OperationClassification.MUTATION: ActorPermission.MUTATE,
            OperationClassification.DESTRUCTIVE: ActorPermission.DESTRUCTIVE,
            OperationClassification.APPROVAL: ActorPermission.APPROVE,
            OperationClassification.AUDIT: ActorPermission.AUDIT,
        }[classification]
