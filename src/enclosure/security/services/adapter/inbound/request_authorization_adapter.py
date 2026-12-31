from dataclasses import dataclass
from typing import ClassVar
from uuid import uuid7

from django.http import HttpRequest
from wireup import injectable

from .....shared.http.authentication import RequestIdentity
from .....shared.http.permissions import RequestAuthorization
from ....errors import UnmappedOperationError
from ...actors.authentication import DjangoActorAuthenticator
from ...enforcement.factory import OperationIntentFactory
from ...facade import SecurityService
from ...policies.model import OperationClassification
from ...policies.registry import OperationPolicyRegistry


@injectable(as_type=RequestAuthorization)
@dataclass(frozen=True)
class RequestAuthorizationAdapter(RequestAuthorization):
    INTENT_CONTEXT_KEY: ClassVar[str] = "enclosure.intent"
    authenticator: DjangoActorAuthenticator
    identity: RequestIdentity
    registry: OperationPolicyRegistry
    intents: OperationIntentFactory
    security: SecurityService

    def authorize(self, request: HttpRequest) -> None:
        self.enforce(request, self.registry.classification(request.method))

    def authorize_read(self, request: HttpRequest) -> None:
        self.enforce(request, OperationClassification.READ)

    def authorize_approval(self, request: HttpRequest) -> None:
        self.enforce(request, OperationClassification.APPROVAL)

    def authorize_personal(self, request: HttpRequest) -> None:
        self.enforce(request, OperationClassification.PERSONAL)

    def authorize_audit(self, request: HttpRequest) -> None:
        self.enforce(request, OperationClassification.AUDIT)

    def enforce(self, request: HttpRequest, classification: OperationClassification) -> None:
        actor = self.authenticator.authenticate(request)
        route = self.route(request)
        policy = self.registry.policy(method=request.method, route=route, classification=classification)
        intent = self.intents.create(
            policy=policy,
            target=self.target(request, route),
            payload=request.body + b"\x00" + request.META["QUERY_STRING"].encode(),
            correlation_id=str(uuid7()),
        )
        self.security.authorize(actor, intent).enforce()
        self.identity.bind(request, actor)
        request.META[self.INTENT_CONTEXT_KEY] = intent.model_dump_json()

    def route(self, request: HttpRequest) -> str:
        resolver_match = request.resolver_match
        if resolver_match is None or resolver_match.route is None:
            raise UnmappedOperationError(request.method, request.path)
        return resolver_match.route

    def target(self, request: HttpRequest, route: str) -> str:
        resolver_match = request.resolver_match
        if resolver_match is None:
            raise UnmappedOperationError(request.method, request.path)
        parameters = "&".join(f"{name}={value}" for name, value in sorted(resolver_match.kwargs.items()))
        return route if not parameters else f"{route}?{parameters}"
