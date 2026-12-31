from abc import ABC, abstractmethod

from django.http import HttpRequest
from modwire_hex.django import DjangoRequest
from ninja_extra.controllers import ControllerBase
from ninja_extra.permissions import BasePermission


class RequestAuthorization(ABC):
    @abstractmethod
    def authorize(self, request: HttpRequest) -> None:
        raise NotImplementedError

    @abstractmethod
    def authorize_read(self, request: HttpRequest) -> None:
        raise NotImplementedError

    @abstractmethod
    def authorize_approval(self, request: HttpRequest) -> None:
        raise NotImplementedError

    @abstractmethod
    def authorize_personal(self, request: HttpRequest) -> None:
        raise NotImplementedError

    @abstractmethod
    def authorize_audit(self, request: HttpRequest) -> None:
        raise NotImplementedError


class SecurityPermission(BasePermission):
    def has_permission(self, request: HttpRequest, controller: ControllerBase) -> bool:
        DjangoRequest.resolve(request, RequestAuthorization).authorize(request)
        return True


class ReadSecurityPermission(BasePermission):
    def has_permission(self, request: HttpRequest, controller: ControllerBase) -> bool:
        DjangoRequest.resolve(request, RequestAuthorization).authorize_read(request)
        return True


class ApprovalPermission(BasePermission):
    def has_permission(self, request: HttpRequest, controller: ControllerBase) -> bool:
        DjangoRequest.resolve(request, RequestAuthorization).authorize_approval(request)
        return True


class PersonalPermission(BasePermission):
    def has_permission(self, request: HttpRequest, controller: ControllerBase) -> bool:
        DjangoRequest.resolve(request, RequestAuthorization).authorize_personal(request)
        return True


class AuditPermission(BasePermission):
    def has_permission(self, request: HttpRequest, controller: ControllerBase) -> bool:
        DjangoRequest.resolve(request, RequestAuthorization).authorize_audit(request)
        return True
