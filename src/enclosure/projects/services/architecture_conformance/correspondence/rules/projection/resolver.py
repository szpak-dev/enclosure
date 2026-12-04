from abc import ABC, abstractmethod

from modwire.application import (
    SourceTypeNode,
)

from ......contracts.correspondence import CorrespondenceContext
from ......contracts.evidence import EvidenceReference, SourceEvidence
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
