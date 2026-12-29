from typing import Annotated

from django.http import HttpRequest
from modwire_hex.django import DjangoRequest
from ninja import Path, Query
from ninja_extra import ControllerBase, api_controller, route

from ...shared.http.authentication import DjangoActorAuthenticator
from ...shared.http.permissions import ApprovalPermission, AuditPermission
from ..services.facade import SecurityService
from . import schemas


@api_controller(
    "/security/approval-requests",
    tags=["Security approvals"],
    permissions=[ApprovalPermission],
)
class ApprovalController(ControllerBase):
    @route.get(
        "/{approval_request_id}",
        response=schemas.ApprovalRequest,
        operation_id="get_approval_request",
        summary="Get an approval request",
        description="Return the exact actor, operation, target, payload digest, expiry, and current resolution state.",
    )
    def get(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Approval request identifier.")],
    ):
        return DjangoRequest.resolve(request, SecurityService).get_approval(approval_request_id)

    @route.get(
        "/guidance-reviews/{approval_request_id}",
        response=schemas.GuidanceDecision,
        operation_id="get_guidance_review",
        summary="Inspect the proposed guidance change",
        description="Read the change, scopes, published references and affected projects before approval.",
    )
    def review(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Review receipt.")],
    ) -> schemas.GuidanceDecision:
        service = DjangoRequest.resolve(request, SecurityService)
        actor = DjangoRequest.resolve(request, DjangoActorAuthenticator).bound_actor(request)
        review = service.read_review(approval_request_id, actor)
        return schemas.GuidanceDecision(
            **review.model_dump(),
            scope_digest=service.get_approval(approval_request_id).payload_digest,
        )

    @route.post(
        "/guidance-reviews/{approval_request_id}/approve",
        response=schemas.ApprovalRequest,
        operation_id="approve_guidance_review",
        summary="Confirm a reviewed guidance scope",
        description="Only a signed-in human may approve this exact change and its affected projects.",
    )
    def approve_review(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Review receipt.")],
        body: schemas.ConfirmReview,
    ) -> schemas.ApprovalRequest:
        view = DjangoRequest.resolve(request, SecurityService).approve_review(
            approval_request_id,
            DjangoRequest.resolve(request, DjangoActorAuthenticator).bound_actor(request),
            body.scope_digest,
        )
        return schemas.ApprovalRequest.model_validate(view)

    @route.post(
        "/{approval_request_id}/approvals",
        response=schemas.ApprovalRequest,
        operation_id="approve_operation",
        summary="Approve an operation once",
        description="Approve one exact pending destructive operation for one-time consumption before expiry.",
    )
    def approve(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Approval request identifier.")],
    ):
        return DjangoRequest.resolve(request, SecurityService).approve(
            approval_request_id,
            DjangoRequest.resolve(request, DjangoActorAuthenticator).bound_actor(request),
        )

    @route.post(
        "/{approval_request_id}/rejections",
        response=schemas.ApprovalRequest,
        operation_id="reject_operation",
        summary="Reject an operation",
        description="Reject one exact pending destructive operation before expiry.",
    )
    def reject(
        self,
        request: HttpRequest,
        approval_request_id: Annotated[str, Path(description="Approval request identifier.")],
    ):
        return DjangoRequest.resolve(request, SecurityService).reject(
            approval_request_id,
            DjangoRequest.resolve(request, DjangoActorAuthenticator).bound_actor(request),
        )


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
