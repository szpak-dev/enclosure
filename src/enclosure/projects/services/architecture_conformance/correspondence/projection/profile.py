from dataclasses import dataclass

from wireup import injectable

from ...evidence.model import (
    ProjectionResult,
    SourceEvidence,
)
from ..model import (
    CorrespondenceContext,
)
from .evaluation import RuleProjectionEvaluator
from .interface import SourceProjector


@injectable(as_type=SourceProjector)
@dataclass(frozen=True)
class ProfileSourceProjector(SourceProjector):
    rules: RuleProjectionEvaluator

    def project(self, evidence: SourceEvidence, context: CorrespondenceContext) -> ProjectionResult:
        return self.rules.evaluate(evidence, context)
