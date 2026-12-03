from abc import ABC, abstractmethod

from .......diagrams.contracts.structure.model import TypeReference
from ...model import (
    CorrespondenceContext,
)
from ...requirements.model import RealizationRequirementReference, RealizationResult


class TypeRealizationResolver(ABC):
    @abstractmethod
    def resolve(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
    ) -> RealizationResult: ...
