from abc import ABC, abstractmethod

from modwire.application import (
    SourceTypeNode,
)

from .......shared.contracts.correspondence import CorrespondenceContext
from .......shared.contracts.evidence import EvidenceReference, SourceEvidence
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
