from abc import ABC, abstractmethod

from ...evidence.model import (
    ProjectionResult,
    SourceEvidence,
)
from ..model import (
    CorrespondenceContext,
)


class SourceProjector(ABC):
    @abstractmethod
    def project(self, evidence: SourceEvidence, context: CorrespondenceContext) -> ProjectionResult: ...
