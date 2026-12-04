from abc import ABC, abstractmethod

from .....contracts.correspondence import CorrespondenceContext
from .....contracts.evidence import ProjectionResult, SourceEvidence


class SourceProjector(ABC):
    @abstractmethod
    def project(self, evidence: SourceEvidence, context: CorrespondenceContext) -> ProjectionResult: ...
