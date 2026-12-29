from abc import ABC, abstractmethod

from ....security.services.actors import Actor
from ....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview


class RecordImpact(ABC):
    @abstractmethod
    def record(self, record_id: str) -> GuidanceImpact:
        raise NotImplementedError

    @abstractmethod
    def preview(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        raise NotImplementedError

    @abstractmethod
    def authorize(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        raise NotImplementedError
