from dataclasses import dataclass

from django.conf import settings
from django.http import HttpRequest
from wireup import injectable

from ....shared.contracts.actor import Actor, ActorKind, ActorPermission, AuthenticationMethod
from ....shared.contracts.credentials import InvalidBearerTokenError
from ....shared.http.authentication import RequestIdentity
from ....shared.http.operations import SessionHeader
from ...errors import SecurityAuthenticationError
from ...operations import SessionReason
from .contract import BearerIdentityProvider


@injectable
@dataclass(frozen=True)
class DjangoActorAuthenticator:
    bearer: BearerIdentityProvider

    def authenticate(self, request: HttpRequest) -> Actor:
        if RequestIdentity.INTERNAL_ACTOR_HEADER in request.headers:
            return self.internal_actor(request.headers[RequestIdentity.INTERNAL_ACTOR_HEADER])
        if request.user.is_authenticated and request.user.is_active:
            session_id = request.session.session_key
            if session_id is None:
                raise SecurityAuthenticationError(SessionReason.REQUIRED)
            permissions = (
                (ActorPermission.ALL,)
                if request.user.is_superuser
                else tuple(sorted(request.user.get_all_permissions()))
            )
            return Actor(
                id=str(request.user.pk),
                kind=ActorKind.HUMAN,
                authentication_method=AuthenticationMethod.SESSION,
                permissions=permissions,
                session_id=session_id,
            )
        if SessionHeader.AUTHORIZATION in request.headers:
            authorization = request.headers[SessionHeader.AUTHORIZATION]
            if authorization.startswith("Bearer "):
                try:
                    return self.bearer.authenticate(authorization.removeprefix("Bearer ")).model_copy(
                        update={"authentication_method": AuthenticationMethod.BEARER}
                    )
                except InvalidBearerTokenError as error:
                    raise SecurityAuthenticationError("invalid_bearer_token") from error
        if settings.LOCAL_DEVELOPMENT:
            return self.development_actor()
        raise SecurityAuthenticationError("credentials_missing")

    def internal_actor(self, envelope: str) -> Actor:
        try:
            actor = self.bearer.authenticate(envelope)
        except InvalidBearerTokenError as error:
            raise SecurityAuthenticationError("invalid_internal_actor_envelope") from error
        return actor.model_copy(update={"authentication_method": AuthenticationMethod.TRUSTED_INTERNAL})

    def development_actor(self) -> Actor:
        return Actor(
            id=settings.SECURITY_LOCAL_ACTOR_ID,
            kind=ActorKind.HUMAN,
            authentication_method=AuthenticationMethod.LOCAL_DEVELOPMENT,
            permissions=(ActorPermission.ALL,),
            session_id="local-development",
        )
