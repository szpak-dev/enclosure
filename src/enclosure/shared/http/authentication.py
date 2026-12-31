from dataclasses import dataclass
from typing import ClassVar

from django.contrib.auth import authenticate, login, logout
from django.http import HttpRequest
from wireup import injectable

from ..contracts.actor import Actor, ActorPermission
from ..contracts.session import AnonymousSession, AuthenticatedSession, LoginCredentials, SessionBackend


@injectable
@dataclass(frozen=True)
class RequestIdentity:
    ACTOR_CONTEXT_KEY: ClassVar[str] = "enclosure.actor"
    INTERNAL_ACTOR_HEADER: ClassVar[str] = "X-Enclosure-Actor-Envelope"

    def bind(self, request: HttpRequest, actor: Actor) -> None:
        request.META[self.ACTOR_CONTEXT_KEY] = actor.model_dump_json()

    def bound_actor(self, request: HttpRequest) -> Actor:
        return Actor.model_validate_json(request.META[self.ACTOR_CONTEXT_KEY])

    def bound_session(self, request: HttpRequest) -> SessionBackend:
        return DjangoSessionBackend(request)


@dataclass(frozen=True)
class DjangoSessionBackend(SessionBackend):
    request: HttpRequest

    def current(self) -> AnonymousSession | AuthenticatedSession:
        user = self.request.user
        if not user.is_authenticated or not user.is_active:
            return AnonymousSession()
        return AuthenticatedSession(
            str(user.pk), user.get_username(), user.has_perms((ActorPermission.READ, ActorPermission.APPROVE))
        )

    def authenticate(self, credentials: LoginCredentials) -> AnonymousSession | AuthenticatedSession:
        user = authenticate(self.request, username=credentials.username, password=credentials.password)
        if user is None:
            return AnonymousSession()
        login(self.request, user)
        return self.current()

    def end(self) -> None:
        logout(self.request)
