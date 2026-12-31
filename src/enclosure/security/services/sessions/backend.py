from dataclasses import dataclass

from django.contrib.auth import authenticate, login, logout
from django.http import HttpRequest
from wireup import injectable

from ....shared.contracts.actor import ActorPermission
from ....shared.contracts.session import AnonymousSession, AuthenticatedSession, LoginCredentials
from ...errors import SecurityAuthenticationError
from ...operations import SessionReason


@injectable
@dataclass(frozen=True)
class DjangoSessionBackend:
    def current(self, request: HttpRequest) -> AnonymousSession | AuthenticatedSession:
        user = request.user
        if not user.is_authenticated or not user.is_active:
            return AnonymousSession()
        return AuthenticatedSession(str(user.pk), user.get_username(), user.has_perm(ActorPermission.APPROVE))

    def authenticate(self, request: HttpRequest, credentials: LoginCredentials) -> AuthenticatedSession:
        user = authenticate(request, username=credentials.username, password=credentials.password)
        if user is None:
            raise SecurityAuthenticationError(SessionReason.LOGIN_FAILED)
        login(request, user)
        return AuthenticatedSession(str(user.pk), user.get_username(), user.has_perm(ActorPermission.APPROVE))

    def end(self, request: HttpRequest) -> None:
        logout(request)
