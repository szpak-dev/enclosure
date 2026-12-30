from dataclasses import dataclass
from hashlib import sha256

from django.conf import settings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

from ....shared.contracts.actor import Actor, ActorKind, AuthenticationMethod
from ....shared.contracts.credentials import InvalidBearerTokenError
from ...services.adapter.outbound.actor_credentials_adapter import ActorCredentialsAdapter


@dataclass(frozen=True)
class McpTokenVerifierAdapter:
    credentials: ActorCredentialsAdapter

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            return self.credentials.access_token(token)
        except InvalidBearerTokenError:
            return None


@dataclass(frozen=True)
class McpActorAuthenticator:
    def authenticate(self) -> Actor:
        if not settings.SECURITY_MCP_AUTH_REQUIRED:
            return Actor(
                id=settings.SECURITY_LOCAL_ACTOR_ID,
                kind=ActorKind.HUMAN,
                authentication_method=AuthenticationMethod.LOCAL_DEVELOPMENT,
                permissions=("*",),
                session_id="local-development",
            )
        access_token = get_access_token()
        if access_token is None or access_token.subject is None:
            raise InvalidBearerTokenError("mcp_bearer_token_missing")
        return Actor(
            id=access_token.subject,
            kind=ActorKind(access_token.client_id),
            authentication_method=AuthenticationMethod.BEARER,
            permissions=tuple(access_token.scopes),
            session_id=sha256(access_token.token.encode()).hexdigest(),
        )

    def settings(self) -> AuthSettings:
        return AuthSettings(
            issuer_url=AnyHttpUrl(settings.SECURITY_MCP_ISSUER_URL),
            resource_server_url=AnyHttpUrl(settings.SECURITY_MCP_RESOURCE_URL),
            required_scopes=[],
        )
