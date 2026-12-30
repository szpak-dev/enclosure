from dataclasses import dataclass
from typing import ClassVar

from django.http import HttpRequest
from wireup import injectable

from ..contracts.actor import Actor


@injectable
@dataclass(frozen=True)
class RequestIdentity:
    ACTOR_CONTEXT_KEY: ClassVar[str] = "enclosure.actor"
    INTERNAL_ACTOR_HEADER: ClassVar[str] = "X-Enclosure-Actor-Envelope"

    def bind(self, request: HttpRequest, actor: Actor) -> None:
        request.META[self.ACTOR_CONTEXT_KEY] = actor.model_dump_json()

    def bound_actor(self, request: HttpRequest) -> Actor:
        return Actor.model_validate_json(request.META[self.ACTOR_CONTEXT_KEY])
