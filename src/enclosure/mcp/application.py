from dataclasses import dataclass, field
from typing import ClassVar

from django.conf import settings
from modwire_hex.django import DjangoNinja, DjangoRequest
from ninja.openapi.schema import OpenAPISchema
from ninja.operation import Operation
from pydantic import JsonValue
from starlette.types import ASGIApp, Receive, Scope, Send

from ..shared.http.operations import OperationAudience
from .adapters.protocol import McpActorAuthenticator, McpProtocolServer, McpTokenVerifierAdapter
from .services.adapter.outbound.actor_credentials_adapter import ActorCredentialsAdapter


class ToolSchema(OpenAPISchema):
    def methods(self, operations: list[Operation]) -> dict[str, JsonValue]:
        return super().methods(
            [
                operation
                for operation in operations
                if operation.openapi_extra is None or OperationAudience.BROWSER not in operation.openapi_extra
            ]
        )


class McpApplication:
    @property
    def schema(self) -> ToolSchema:
        api = DjangoNinja.api()
        return ToolSchema(api, path_prefix=api.get_root_path({}))

    def build(self) -> ASGIApp:
        with DjangoRequest.enter_scope() as scope:
            credentials = scope.get(ActorCredentialsAdapter)
        return McpProtocolServer(
            release=settings.RELEASE_VERSION,
            actor_authenticator=McpActorAuthenticator(),
            token_verifier=McpTokenVerifierAdapter(credentials=credentials),
        ).build()


@dataclass(frozen=True)
class RoutingApplication:
    factory: ClassVar[McpApplication] = McpApplication()
    django: ASGIApp
    mcp: ASGIApp = field(default_factory=factory.build)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self.mcp(scope, receive, send)
        elif scope["type"] == "http" and scope["path"].rstrip("/") == "/mcp":
            await self.mcp(scope, receive, send)
        else:
            await self.django(scope, receive, send)
