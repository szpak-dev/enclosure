from abc import ABC, abstractmethod

from .......shared.contracts.correspondence import CorrespondenceContext
from .......shared.contracts.realization import RealizationRequirementReference, RealizationResult
from .......shared.contracts.universal import TypeReference


class TypeRealizationResolver(ABC):
    @abstractmethod
    def resolve(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
    ) -> RealizationResult: ...
