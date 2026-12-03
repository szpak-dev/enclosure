from abc import ABC, abstractmethod

from modwire.application import (
    SourceTypeNode,
)

from ....evidence.model import EvidenceReference, SourceEvidence
from ...model import CorrespondenceContext
from .model import RuleProjectionResult


class TypeProjectionResolver(ABC):
    @abstractmethod
    def resolve(
        self,
        node: SourceTypeNode,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
    ) -> RuleProjectionResult: ...
