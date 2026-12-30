from dataclasses import dataclass

from django.conf import settings
from modwire_hex.django import DjangoRequest
from starlette.types import ASGIApp, Receive, Scope, Send

from .adapters.protocol import McpActorAuthenticator, McpProtocolServer, McpTokenVerifierAdapter
from .services.adapter.outbound.actor_credentials_adapter import ActorCredentialsAdapter


@dataclass(frozen=True)
class RoutingApplication:
    django: ASGIApp
    mcp: ASGIApp

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self.mcp(scope, receive, send)
        elif scope["type"] == "http" and scope["path"].rstrip("/") == "/mcp":
            await self.mcp(scope, receive, send)
        else:
            await self.django(scope, receive, send)


class McpApplication:
    def build(self) -> ASGIApp:
        with DjangoRequest.enter_scope() as scope:
            credentials = scope.get(ActorCredentialsAdapter)
        return McpProtocolServer(
            release=settings.RELEASE_VERSION,
            actor_authenticator=McpActorAuthenticator(),
            token_verifier=McpTokenVerifierAdapter(credentials=credentials),
        ).build()
