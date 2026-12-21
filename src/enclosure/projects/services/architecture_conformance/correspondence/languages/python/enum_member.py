from dataclasses import dataclass

from modwire.application import DeclarationIdentity, SourceNamedTypeForm, SourceTypeKind, SourceTypeNode

from .......shared.contracts.correspondence import CorrespondenceContext, SourceTypeSelector, UnverifiedReason
from .......shared.contracts.evidence import EvidenceReference, SourceEvidence
from ...rules.projection.model import RuleNotApplicable, RuleProjectionKind, RuleProjectionResult
from ...rules.projection.resolver import TypeProjectionResolver
from ...rules.projection.rule import ProjectionRule


@dataclass(frozen=True)
class EnumMemberProjectionRule(ProjectionRule):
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
        owners: list[DeclarationIdentity] = []
        for child in node.children:
            if child.form.kind == SourceTypeKind.IMPORTED_MEMBER:
                return self.unresolved(
                    reference,
                    evidence,
                    context,
                    UnverifiedReason.UNRESOLVED_NOMINAL_IDENTITY,
                    "The import is known, but the code map could not resolve the member declaration.",
                )
            if child.form.kind == SourceTypeKind.ENUM_MEMBER:
                owners.append(child.form.owner_declaration_id)
        if not owners:
            return RuleProjectionResult(RuleNotApplicable())
        if len(owners) != len(node.children):
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.UNSUPPORTED_SOURCE_FORM,
                "An alternative lacks a resolved enum member and owner.",
            )
        owner = owners[0]
        if any(other != owner for other in owners):
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.RULE_PRECONDITION_UNPROVEN,
                "The alternatives must belong to exactly one enum declaration.",
            )
        owner_type = SourceTypeNode(
            form=SourceNamedTypeForm(kind=SourceTypeKind.NAMED, name=owner.qualified_name), children=()
        )
        result = resolver.resolve(owner_type, reference, evidence, context)
        if result.root.kind == RuleProjectionKind.PROJECTED and any(
            not fact.provenance.nominal_binding_ids for fact in result.root.established
        ):
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.NO_APPLICABLE_RULE,
                "The enum owner requires a nominal binding at this use site.",
            )
        return result
