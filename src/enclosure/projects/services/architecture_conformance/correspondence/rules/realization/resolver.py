from abc import ABC, abstractmethod

from .......diagrams.contracts import TypeReference
from ......contracts.correspondence import CorrespondenceContext
from ......contracts.realization import RealizationRequirementReference, RealizationResult


class TypeRealizationResolver(ABC):
    @abstractmethod
    def resolve(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
    ) -> RealizationResult: ...
