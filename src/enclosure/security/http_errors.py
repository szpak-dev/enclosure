from django.http import HttpRequest, HttpResponse
from modwire_hex.django import DjangoNinja, DjangoRequest

from ..shared.http.operations import ApprovalOperation
from ..shared.siren.service import SirenConfigurationService
from .errors import (
    ApprovalReason,
    ApprovalResolutionError,
    SecurityApprovalRequiredError,
    SecurityAuthenticationError,
    SecurityAuthorizationError,
    UnmappedOperationError,
)
from .services.facade import SecurityService


class SecurityExceptionHandlers:
    def configure(self) -> None:
        api = DjangoNinja.api()
        api.add_exception_handler(SecurityAuthenticationError, self.authentication_response)
        api.add_exception_handler(SecurityAuthorizationError, self.authorization_response)
        api.add_exception_handler(SecurityApprovalRequiredError, self.approval_required_response)
        api.add_exception_handler(ApprovalResolutionError, self.approval_resolution_response)
        api.add_exception_handler(UnmappedOperationError, self.unmapped_operation_response)

    def authentication_response(self, request: HttpRequest, error: SecurityAuthenticationError) -> HttpResponse:
        return DjangoNinja.api().create_response(
            request, {"detail": str(error), "reason_code": error.reason_code}, status=401
        )

    def authorization_response(self, request: HttpRequest, error: SecurityAuthorizationError) -> HttpResponse:
        return DjangoNinja.api().create_response(
            request,
            {"detail": str(error), "execution_id": error.execution_id, "reason_code": error.reason_code},
            status=403,
        )

    def approval_required_response(
        self,
        request: HttpRequest,
        error: SecurityApprovalRequiredError,
    ) -> HttpResponse:
        # The failed mutation has rolled back. Only a verified matching receipt reaches this branch.
        if error.reason_code == ApprovalReason.SHARED:
            DjangoRequest.resolve(request, SecurityService).retry_review(error.approval_request_id)
        return DjangoNinja.api().create_response(
            request,
            {
                "detail": str(error),
                "execution_id": error.execution_id,
                "reason_code": error.reason_code,
                "approval_request_id": error.approval_request_id,
                "browser": DjangoRequest.resolve(request, SirenConfigurationService).browser_target(
                    ApprovalOperation.READ if error.reason_code == ApprovalReason.SHARED else ApprovalOperation.REQUEST,
                    approval_request_id=error.approval_request_id,
                ),
                "expires_at": error.expires_at.isoformat(),
            },
            status=409,
        )

    def approval_resolution_response(self, request: HttpRequest, error: ApprovalResolutionError) -> HttpResponse:
        return DjangoNinja.api().create_response(request, {"detail": str(error)}, status=409)

    def unmapped_operation_response(self, request: HttpRequest, error: UnmappedOperationError) -> HttpResponse:
        return DjangoNinja.api().create_response(
            request,
            {"detail": "The operation has no authorization policy.", "reason_code": "operation_unmapped"},
            status=500,
        )
