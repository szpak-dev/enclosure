from abc import ABC, abstractmethod

from ..catalogue.model import CorrespondenceProfile


class LanguageProfileProvider(ABC):
    @abstractmethod
    def profile(self) -> CorrespondenceProfile: ...
