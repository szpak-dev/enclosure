from dataclasses import dataclass

from modwire.application import SourceTypeNode

from .......shared.contracts.correspondence import CorrespondenceContext, SourceTypeSelector, UnverifiedReason
from .......shared.contracts.evidence import (
    CorrespondenceProvenance,
    EvidenceReference,
    FactValueKind,
    SourceEvidence,
    UnresolvedFact,
)
from .......shared.contracts.universal import ModelIdentity, TypeReference
from ......errors import ProjectsError
from .model import RuleNotApplicable, RuleProjected, RuleProjectionKind, RuleProjectionResult
from .resolver import TypeProjectionResolver
from .rule import ProjectionRule


@dataclass(frozen=True)
class GenericTypeProjectionRule(ProjectionRule):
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
        return self.project_arguments(node, reference, evidence, context, resolver)

    def project_arguments(
        self,
        node: SourceTypeNode,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
        resolver: TypeProjectionResolver,
    ) -> RuleProjectionResult:
        arguments: list[TypeReference] = []
        provenances: list[CorrespondenceProvenance] = []
        unresolved: list[UnresolvedFact] = []
        for child in node.children:
            result = resolver.resolve(child, reference, evidence, context).root
            if result.kind == RuleProjectionKind.NOT_APPLICABLE:
                return self.unresolved(
                    reference,
                    evidence,
                    context,
                    UnverifiedReason.NO_APPLICABLE_RULE,
                    "A required generic argument has no applicable correspondence rule.",
                )
            unresolved.extend(result.unresolved)
            if len(result.established) == 1:
                value = result.established[0].fact.value.root
                if value.kind != FactValueKind.TYPEFACT:
                    raise ProjectsError("A type resolver returned a non-type fact.")
                arguments.append(value.reference)
                provenances.append(result.established[0].provenance)
        if unresolved:
            return RuleProjectionResult(RuleProjected(established=(), unresolved=tuple(unresolved)))
        if len(arguments) != len(node.children):
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.AMBIGUOUS_RULES,
                "A required generic argument has no unique established type.",
            )
        return self.typed(self.target, tuple(arguments), reference, evidence, context, tuple(provenances))
