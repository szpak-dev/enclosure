from dataclasses import dataclass

from mcp.server.auth.provider import AccessToken
from wireup import injectable

from .....security.services.adapter.inbound.bearer_identity_adapter import BearerIdentityAdapter
from .....shared.contracts.actor import Actor


@injectable
@dataclass(frozen=True)
class ActorCredentialsAdapter:
    identity: BearerIdentityAdapter

    def access_token(self, token: str) -> AccessToken:
        actor = self.identity.authenticate(token)
        return AccessToken(token=token, client_id=actor.kind.value, scopes=list(actor.permissions), subject=actor.id)

    def envelope(self, actor: Actor) -> str:
        return self.identity.issue(actor)
