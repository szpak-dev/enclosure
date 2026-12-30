from collections.abc import Callable
from dataclasses import dataclass

from django.http import HttpRequest, HttpResponse
from modwire_hex.django import DjangoRequest

from ..shared.http.authentication import RequestIdentity
from .services.adapter.inbound.request_authorization_adapter import RequestAuthorizationAdapter
from .services.audit import ExecutionOutcome
from .services.facade import SecurityService
from .services.policies import OperationIntent


@dataclass(frozen=True)
class SecurityOutcomeMiddleware:
    get_response: Callable[[HttpRequest], HttpResponse]

    def __call__(self, request: HttpRequest) -> HttpResponse:
        try:
            response = self.get_response(request)
        except BaseException:
            self.record(request, ExecutionOutcome.INTERRUPTED)
            raise
        outcome = ExecutionOutcome.SUCCEEDED if response.status_code < 400 else ExecutionOutcome.FAILED
        self.record(request, outcome)
        return response

    def record(self, request: HttpRequest, outcome: ExecutionOutcome) -> None:
        if RequestIdentity.ACTOR_CONTEXT_KEY not in request.META:
            return
        authenticator = DjangoRequest.resolve(request, RequestIdentity)
        actor = authenticator.bound_actor(request)
        intent = OperationIntent.model_validate_json(request.META[RequestAuthorizationAdapter.INTENT_CONTEXT_KEY])
        DjangoRequest.resolve(request, SecurityService).record_outcome(actor, intent, outcome)
