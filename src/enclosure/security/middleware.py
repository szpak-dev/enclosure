from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPMethod, HTTPStatus

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.middleware.csrf import CsrfViewMiddleware, get_token
from django.utils.cache import patch_cache_control
from modwire_hex.django import DjangoNinja, DjangoRequest

from ..shared.http.authentication import RequestIdentity
from ..shared.http.operations import SessionHeader, SessionOperation
from .operations import SessionReason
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


class BrowserSessionMiddleware(CsrfViewMiddleware):
    def process_view(
        self,
        request: HttpRequest,
        callback: Callable[..., HttpResponse],
        callback_args: tuple[object, ...],
        callback_kwargs: dict[str, object],
    ) -> HttpResponse | None:
        match = request.resolver_match
        if match is None or match.namespace != DjangoNinja.api().urls_namespace:
            return None
        if SessionHeader.USER in request.headers and (
            not request.user.is_authenticated or request.headers[SessionHeader.USER] != str(request.user.pk)
        ):
            return JsonResponse(
                {"detail": "The signed-in account changed.", "reason_code": SessionReason.ACCOUNT_CHANGED},
                status=HTTPStatus.UNAUTHORIZED,
            )
        if match.url_name in SessionOperation:
            get_token(request)
        elif (
            SessionHeader.FETCH_MODE in request.headers
            and not request.user.is_authenticated
            and SessionHeader.AUTHORIZATION not in request.headers
        ):
            return JsonResponse(
                {"detail": "Sign in to continue.", "reason_code": SessionReason.REQUIRED},
                status=HTTPStatus.UNAUTHORIZED,
            )
        elif not request.user.is_authenticated:
            return None
        if request.method == HTTPMethod.POST:
            _ = request.body
        denied = super().process_view(request, self.get_response, callback_args, callback_kwargs)
        if denied is not None:
            return JsonResponse(
                {"detail": "Refresh the session and try again.", "reason_code": SessionReason.CSRF},
                status=HTTPStatus.FORBIDDEN,
                headers={SessionHeader.CSRF_REFRESH.value: SessionReason.REQUIRED.value},
            )
        return None

    def process_response(self, request: HttpRequest, response: HttpResponse) -> HttpResponse:
        match = request.resolver_match
        if match is not None and match.namespace == DjangoNinja.api().urls_namespace:
            if match.url_name == SessionOperation.LOGIN and response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
                locked = JsonResponse(
                    {"detail": "Too many sign-in attempts. Try again later.", "reason_code": SessionReason.LOCKED},
                    status=HTTPStatus.TOO_MANY_REQUESTS,
                )
                response.content = locked.content
                response[SessionHeader.CONTENT_TYPE.value] = locked[SessionHeader.CONTENT_TYPE.value]
            patch_cache_control(response, private=True, no_store=True)
            if request.user.is_authenticated:
                response[SessionHeader.USER.value] = str(request.user.pk)
        return super().process_response(request, response)
