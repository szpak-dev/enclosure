from dataclasses import dataclass

from modwire.application import SourceTypeNode

from .......diagrams.contracts import ModelIdentity
from ......contracts.correspondence import CorrespondenceContext, SourceTypeSelector, UnverifiedReason
from ......contracts.evidence import EvidenceReference, SourceEvidence
from .model import RuleNotApplicable, RuleProjectionResult
from .resolver import TypeProjectionResolver
from .rule import ProjectionRule


@dataclass(frozen=True)
class NamedTypeProjectionRule(ProjectionRule):
    selector: SourceTypeSelector
    target: ModelIdentity

    def project(
        self, evidence: SourceEvidence, context: CorrespondenceContext, resolver: TypeProjectionResolver
    ) -> RuleProjectionResult:
        return RuleProjectionResult(RuleNotApplicable())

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
        if node.children:
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.ASSERTED_FACT_LOSS,
                "A named scalar rule cannot discard generic arguments.",
            )
        return self.typed(self.target, (), reference, evidence, context)
