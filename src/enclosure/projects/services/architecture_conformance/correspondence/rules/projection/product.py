from dataclasses import dataclass

from modwire.application import SourceTypeNode

from ....evidence.model import EvidenceReference, SourceEvidence
from ...model import CorrespondenceContext
from .generic import GenericTypeProjectionRule
from .model import RuleNotApplicable, RuleProjectionResult
from .resolver import TypeProjectionResolver


@dataclass(frozen=True)
class ProductTypeProjectionRule(GenericTypeProjectionRule):
    def project_type(
        self,
        node: SourceTypeNode,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
        resolver: TypeProjectionResolver,
    ) -> RuleProjectionResult:
        if not self.selected(node, self.selector):
            return RuleProjectionResult(RuleNotApplicable())
        return self.project_arguments(node, reference, evidence, context, resolver)
