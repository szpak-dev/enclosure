from dataclasses import dataclass

from wireup import injectable

from ......shared.contracts.correspondence import CorrespondenceContext
from ......shared.contracts.evidence import ProjectionResult, SourceEvidence
from .evaluation import RuleProjectionEvaluator
from .interface import SourceProjector


@injectable(as_type=SourceProjector)
@dataclass(frozen=True)
class ProfileSourceProjector(SourceProjector):
    rules: RuleProjectionEvaluator

    def project(self, evidence: SourceEvidence, context: CorrespondenceContext) -> ProjectionResult:
        return self.rules.evaluate(evidence, context)
