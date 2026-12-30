from abc import ABC, abstractmethod

from .actor import Actor
from .guidance import GuidanceChange, GuidanceImpact, GuidancePreview


class GuidanceReview(ABC):
    @abstractmethod
    def lock(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def impact(self, targets: tuple[str, ...]) -> GuidanceImpact:
        raise NotImplementedError

    @abstractmethod
    def preview(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        raise NotImplementedError

    @abstractmethod
    def authorize(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        raise NotImplementedError
