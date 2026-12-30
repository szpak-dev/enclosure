from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.actor import Actor
from ...actors.contract import BearerIdentityProvider


@injectable
@dataclass(frozen=True)
class BearerIdentityAdapter:
    provider: BearerIdentityProvider

    def authenticate(self, token: str) -> Actor:
        return self.provider.authenticate(token)

    def issue(self, actor: Actor) -> str:
        return self.provider.issue(actor)
