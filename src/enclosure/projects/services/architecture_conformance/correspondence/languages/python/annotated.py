from dataclasses import dataclass

from modwire.application import SourceTypeNode

from .......shared.contracts.correspondence import CorrespondenceContext, SourceTypeSelector, UnverifiedReason
from .......shared.contracts.evidence import EvidenceReference, SourceEvidence
from ...rules.projection.model import RuleNotApplicable, RuleProjectionResult
from ...rules.projection.resolver import TypeProjectionResolver
from ...rules.projection.rule import ProjectionRule


@dataclass(frozen=True)
class AnnotatedTypeProjectionRule(ProjectionRule):
    selector: SourceTypeSelector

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
        if len(node.children) < 2:
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.RULE_PRECONDITION_UNPROVEN,
                "An annotated type requires an underlying type and metadata.",
            )
        return resolver.resolve(node.children[0], reference, evidence, context)
