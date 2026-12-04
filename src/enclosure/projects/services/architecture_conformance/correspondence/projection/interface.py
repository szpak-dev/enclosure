from abc import ABC, abstractmethod

from ......shared.contracts.correspondence import CorrespondenceContext
from ......shared.contracts.evidence import ProjectionResult, SourceEvidence


class SourceProjector(ABC):
    @abstractmethod
    def project(self, evidence: SourceEvidence, context: CorrespondenceContext) -> ProjectionResult: ...
