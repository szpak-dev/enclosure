from http import HTTPStatus
from typing import Annotated

from django.http import HttpRequest
from modwire_hex.django import DjangoRequest
from ninja import Path, Query
from ninja_extra import ControllerBase, api_controller, http_get, route
from sirenity import SirenFollowUp, SirenScope, siren_follow_ups, siren_pagination

from ...shared.contracts.pagination import CursorStart
from ...shared.contracts.session import AnonymousSession, AuthenticatedSession, LoginCredentials
from ...shared.http.authentication import RequestIdentity
from ...shared.http.operations import ApprovalOperation, OperationAudience, ResourceReadErrors, SessionOperation
from ...shared.http.permissions import ApprovalPermission, AuditPermission
from ...shared.schemas import ApiError, AuthenticationFailure, AuthorizationFailure, CursorQuery, InvalidInput
from ..services.facade import AfterApproval, PendingApprovalPage, SecurityService
from . import schemas


@api_controller("/security/session", tags=["Browser session"], permissions=[])
class SessionController(ControllerBase):
    @route.get(
        "",
        response={HTTPStatus.OK: schemas.SessionStatus, HTTPStatus.UNAUTHORIZED: AuthenticationFailure},
        operation_id=SessionOperation.CURRENT.value,
        url_name=SessionOperation.CURRENT.value,
        description="Discover the current browser session and initialize CSRF protection.",
        summary="Get browser session",
    )
    @OperationAudience.BROWSER.mark
    def current(self, request: HttpRequest) -> schemas.SessionStatus:
        return schemas.SessionStatus(
            session=DjangoRequest.resolve(request, SecurityService).get_session(
                DjangoRequest.resolve(request, RequestIdentity).bound_session(request)
            )
        )

    @route.post(
        "/login",
        response={
            HTTPStatus.OK: AuthenticatedSession,
            HTTPStatus.BAD_REQUEST: ApiError,
            HTTPStatus.UNAUTHORIZED: AuthenticationFailure,
            HTTPStatus.FORBIDDEN: AuthenticationFailure,
            HTTPStatus.UNPROCESSABLE_ENTITY: InvalidInput,
            HTTPStatus.TOO_MANY_REQUESTS: schemas.LoginLockout,
        },
        operation_id=SessionOperation.LOGIN.value,
        url_name=SessionOperation.LOGIN.value,
        description="Authenticate this browser with a username and password.",
        summary="Sign in",
    )
    @OperationAudience.BROWSER.mark
    def login(self, request: HttpRequest, body: schemas.Login) -> AuthenticatedSession:
        return DjangoRequest.resolve(request, SecurityService).login(
            DjangoRequest.resolve(request, RequestIdentity).bound_session(request),
            LoginCredentials(body.username, body.password),
        )

    @route.post(
        "/logout",
        response={
            HTTPStatus.OK: AnonymousSession,
            HTTPStatus.UNAUTHORIZED: AuthenticationFailure,
            HTTPStatus.FORBIDDEN: AuthenticationFailure,
        },
        operation_id=SessionOperation.LOGOUT.value,
        url_name=SessionOperation.LOGOUT.value,
        description="End the current browser session.",
        summary="Sign out",
    )
    @OperationAudience.BROWSER.mark
    def logout(self, request: HttpRequest) -> AnonymousSession:
        return DjangoRequest.resolve(request, SecurityService).logout(
            DjangoRequest.resolve(request, RequestIdentity).bound_session(request)
        )


@api_controller(
    "/security",
    tags=["Security approvals"],
    permissions=[ApprovalPermission],
)
class ApprovalController(ControllerBase):
    @siren_pagination(
        http_get,
        "/pending-approvals",
        response=PendingApprovalPage,
        operation_id=ApprovalOperation.FIND.value,
        continuation={"after": "end_cursor"},
        source_inputs={},
        item_follow_ups={},
        status=HTTPStatus.OK,
        summary="List pending approvals",
        description="List pending requests assigned to the signed-in reviewer, earliest expiry first.",
    )
    @OperationAudience.BROWSER.mark
    @ResourceReadErrors().declare
    def find(
        self,
        request: HttpRequest,
        query: Query[CursorQuery],
    ) -> PendingApprovalPage:
        return DjangoRequest.resolve(request, SecurityService).find_pending_approvals(
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
            CursorStart.FIRST if query.after == CursorStart.FIRST else AfterApproval(query.after),
        )

    @route.get(
        "/approval-requests/{approval_request_id}",
        response=schemas.ApprovalInspection,
        operation_id=ApprovalOperation.REQUEST.value,
        summary="Get an approval request",
        description="Return the exact actor, operation, target, payload digest, expiry, and current resolution state.",
    )
    @ResourceReadErrors().declare
    def get(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Approval request identifier.")],
    ) -> schemas.ApprovalInspection:
        service = DjangoRequest.resolve(request, SecurityService)
        actor = DjangoRequest.resolve(request, RequestIdentity).bound_actor(request)
        access = service.get_approval(approval_request_id, actor, guidance=False)
        return schemas.ApprovalInspection(**access.request.model_dump(), can_decide=access.can_decide)

    @siren_follow_ups(
        http_get,
        "/approval-requests/guidance-reviews/{approval_request_id}",
        follow_ups={
            "request": SirenFollowUp(
                operation_id=ApprovalOperation.REQUEST.value,
                parameters={"path.approval_request_id": "receipt"},
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=HTTPStatus.OK,
        response=schemas.GuidanceDecision,
        operation_id=ApprovalOperation.READ.value,
        summary="Inspect the proposed guidance change",
        description="Read the change, scopes, published references and affected projects before approval.",
    )
    @ResourceReadErrors().declare
    def review(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Review receipt.")],
    ) -> schemas.GuidanceDecision:
        service = DjangoRequest.resolve(request, SecurityService)
        actor = DjangoRequest.resolve(request, RequestIdentity).bound_actor(request)
        review = service.read_review(approval_request_id, actor)
        access = service.get_approval(approval_request_id, actor, guidance=True)
        return schemas.GuidanceDecision(
            request=schemas.ApprovalRequest.model_validate(access.request),
            can_decide=access.can_decide,
            **review.model_dump(),
            scope_digest=access.request.payload_digest,
        )

    @route.post(
        "/approval-requests/guidance-reviews/{approval_request_id}/approve",
        response={
            HTTPStatus.OK: schemas.ApprovalRequest,
            HTTPStatus.BAD_REQUEST: ApiError,
            HTTPStatus.UNAUTHORIZED: AuthenticationFailure,
            HTTPStatus.FORBIDDEN: AuthorizationFailure,
            HTTPStatus.NOT_FOUND: ApiError,
            HTTPStatus.CONFLICT: ApiError,
            HTTPStatus.UNPROCESSABLE_ENTITY: InvalidInput,
        },
        operation_id=ApprovalOperation.CONFIRM.value,
        summary="Confirm a reviewed guidance scope",
        description="Only a signed-in human may approve this exact change and its affected projects.",
    )
    @OperationAudience.BROWSER.mark
    def approve_review(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Review receipt.")],
        body: schemas.ConfirmReview,
    ) -> schemas.ApprovalRequest:
        view = DjangoRequest.resolve(request, SecurityService).approve_review(
            approval_request_id,
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
            body.scope_digest,
        )
        return schemas.ApprovalRequest.model_validate(view)

    @route.post(
        "/approval-requests/{approval_request_id}/approvals",
        response={
            HTTPStatus.OK: schemas.ApprovalRequest,
            HTTPStatus.UNAUTHORIZED: AuthenticationFailure,
            HTTPStatus.FORBIDDEN: AuthorizationFailure,
            HTTPStatus.NOT_FOUND: ApiError,
            HTTPStatus.CONFLICT: ApiError,
            HTTPStatus.UNPROCESSABLE_ENTITY: InvalidInput,
        },
        operation_id=ApprovalOperation.APPROVE.value,
        summary="Approve an operation once",
        description="Approve one exact pending destructive operation for one-time consumption before expiry.",
    )
    @OperationAudience.BROWSER.mark
    def approve(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Approval request identifier.")],
    ) -> schemas.ApprovalRequest:
        view = DjangoRequest.resolve(request, SecurityService).approve(
            approval_request_id,
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
        )
        return schemas.ApprovalRequest.model_validate(view)

    @route.post(
        "/approval-requests/{approval_request_id}/rejections",
        response={
            HTTPStatus.OK: schemas.ApprovalRequest,
            HTTPStatus.UNAUTHORIZED: AuthenticationFailure,
            HTTPStatus.FORBIDDEN: AuthorizationFailure,
            HTTPStatus.NOT_FOUND: ApiError,
            HTTPStatus.CONFLICT: ApiError,
            HTTPStatus.UNPROCESSABLE_ENTITY: InvalidInput,
        },
        operation_id=ApprovalOperation.REJECT.value,
        summary="Reject an operation",
        description="Reject one exact pending destructive operation before expiry.",
    )
    @OperationAudience.BROWSER.mark
    def reject(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Approval request identifier.")],
    ) -> schemas.ApprovalRequest:
        view = DjangoRequest.resolve(request, SecurityService).reject(
            approval_request_id,
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
        )
        return schemas.ApprovalRequest.model_validate(view)


@api_controller(
    "/security/audit-events",
    tags=["Security audit"],
    permissions=[AuditPermission],
)
class AuditController(ControllerBase):
    @route.get(
        "",
        response=schemas.AuditEventPage,
        operation_id="find_audit_events",
        summary="List security audit events",
        description="Return a bounded page of immutable authorization and execution audit events.",
    )
    def find(self, request: HttpRequest, query: Query[schemas.FindAuditEvents]):
        return DjangoRequest.resolve(request, SecurityService).find_audit_events(query.offset, query.limit)
