from dataclasses import dataclass

from modwire.application import SourceTupleElementMode, SourceTypeKind
from wireup import injectable

from ......shared.contracts.correspondence import RuleRevision, SourceNameReference, UnverifiedReason
from ......shared.contracts.evidence import EvidenceContext, FactValue, FactValueKind, TypeFact, TypeUse
from ......shared.contracts.universal import ModelIdentity, TypeReference
from ......shared.contracts.vocabulary import ConstructorKind
from .....errors import ProjectsError
from ..catalogue.model import CorrespondenceContext
from ..rules.projection.model import RuleProjectionResult
from .callable import CallableCorrespondence
from .eligibility import EvidenceEligibility


@injectable
@dataclass(frozen=True)
class StructuralTypeCorrespondence:
    callables: CallableCorrespondence
    eligibility: EvidenceEligibility

    def project(self, use: TypeUse, context: CorrespondenceContext) -> RuleProjectionResult:
        reasons = self.eligibility.limitations(use, context.capture.capabilities())
        if reasons:
            return context.unresolved(
                use.reference, reasons, f"Insufficient public type evidence at child path {use.child_path}."
            )
        children = tuple(self.project(use.child(i), context) for i in range(len(use.node().children)))
        unresolved = tuple(item for child in children for item in child.unresolved)
        if unresolved:
            return RuleProjectionResult((), unresolved)
        return self.resolve(use, context, children)

    def resolve(
        self, use: TypeUse, context: CorrespondenceContext, children: tuple[RuleProjectionResult, ...]
    ) -> RuleProjectionResult:
        form = use.node().form
        reference = use.reference
        if form.kind == SourceTypeKind.CALLABLE:
            limitations = self.callables.limitations(form)
            if limitations:
                return context.unresolved(reference, limitations, "A fixed ordered input list is required.")
            if len(children) != len(form.parameter_metadata) + 1:
                return context.unresolved(
                    reference, (UnverifiedReason.ASSERTED_FACT_LOSS,), "Callable input or result evidence is incomplete."
                )
            return self.typed(use, context, self.callables.target, children)
        if form.kind == SourceTypeKind.ARRAY:
            return self.typed(use, context, ConstructorKind.SEQUENCE.identity, children)
        if form.kind == SourceTypeKind.TUPLE:
            target = (
                ConstructorKind.PRODUCT
                if form.element_mode == SourceTupleElementMode.FIXED
                else ConstructorKind.SEQUENCE
            )
            return self.typed(use, context, target.identity, children)
        if form.kind == SourceTypeKind.UNION:
            return self.typed(use, context, ConstructorKind.CHOICE.identity, children)
        if form.kind == SourceTypeKind.ENUM_MEMBER:
            return self.named(use, context, form.owner_declaration_id.qualified_name, children, nominal_only=True)
        if form.kind == SourceTypeKind.NAMED:
            return self.named(use, context, form.name, children, nominal_only=False)
        return context.unresolved(
            reference, (UnverifiedReason.UNSUPPORTED_SOURCE_FORM,), "No structural correspondence for this form."
        )

    def named(
        self,
        use: TypeUse,
        context: CorrespondenceContext,
        name: str,
        children: tuple[RuleProjectionResult, ...],
        *,
        nominal_only: bool,
    ) -> RuleProjectionResult:
        coordinate = use.reference.coordinate
        source = SourceNameReference(
            scope_key=context.scope.key, path=coordinate.path, owners=coordinate.owners, name=name
        )
        bindings = context.nominal_bindings_by_source
        if source in bindings:
            binding = bindings[source]
            return self.typed(use, context, binding.universal_identity, children, bindings=(binding.id,))
        mappings = context.profile.by_name
        if nominal_only or name not in mappings:
            return context.unresolved(
                use.reference,
                (UnverifiedReason.UNRESOLVED_NOMINAL_IDENTITY if nominal_only else UnverifiedReason.NO_APPLICABLE_RULE,),
                "No accepted correspondence establishes this source reference.",
            )
        if len(mappings[name]) != 1:
            return context.unresolved(
                use.reference, (UnverifiedReason.AMBIGUOUS_RULES,), "Multiple mappings select the same source name."
            )
        mapping = mappings[name][0]
        return self.typed(use, context, mapping.target, children, rules=(mapping.revision,))

    def typed(
        self,
        use: TypeUse,
        context: CorrespondenceContext,
        target: ModelIdentity,
        children: tuple[RuleProjectionResult, ...],
        rules: tuple[RuleRevision, ...] = (),
        bindings: tuple[str, ...] = (),
    ) -> RuleProjectionResult:
        reference = use.reference
        if target not in context.model.by_identity:
            return context.unresolved(
                reference, (UnverifiedReason.UNSUPPORTED_SOURCE_FORM,), "This constructor is outside the pinned model."
            )
        declaration = context.model.resolve(target)
        if declaration.alternatives:
            return context.unresolved(
                reference,
                (UnverifiedReason.RULE_PRECONDITION_UNPROVEN,),
                "A name alone cannot establish the alternatives of a closed choice.",
            )
        arguments: list[TypeReference] = []
        origins = [context.provenance(reference, rules, bindings)]
        for child in children:
            (fact,) = child.established
            value = fact.fact.value.root
            if value.kind != FactValueKind.TYPEFACT:
                raise ProjectsError("A type argument must establish a type fact.")
            arguments.append(value.reference)
            origins.append(fact.provenance)
        result = TypeReference(declaration=target, arguments=tuple(arguments))
        if target == ConstructorKind.CHOICE.identity:
            result = ConstructorKind.CHOICE.reference(result.arguments)
        if not declaration.arity.accepts(len(result.arguments)):
            return context.unresolved(
                reference, (UnverifiedReason.ASSERTED_FACT_LOSS,), "Arguments do not satisfy the declared arity."
            )
        return context.established(
            reference, FactValue(TypeFact(reference=result)), EvidenceContext(context.inputs).merge(tuple(origins))
        )
