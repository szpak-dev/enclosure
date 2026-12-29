from dataclasses import dataclass

from modwire.application import (
    CapabilityStatus,
    SourceClassMethod,
    SourceParameterBindingKind,
    SourceParameterKind,
    SourceTypeKind,
)
from wireup import injectable

from ......shared.contracts.correspondence import UnverifiedReason
from ......shared.contracts.evidence import (
    EvidenceContext,
    EvidenceReference,
    FactFacet,
    FactValue,
    MemberCoordinate,
    NamedMemberCoordinate,
    ParametersFact,
    ResultFact,
    TypeUse,
)
from ..catalogue.model import CorrespondenceContext
from ..rules.projection.model import RuleProjectionResult
from .eligibility import EvidenceEligibility
from .structure import StructuralTypeCorrespondence


@injectable
@dataclass(frozen=True)
class SignatureCorrespondence:
    eligibility: EvidenceEligibility
    structure: StructuralTypeCorrespondence

    def reference(
        self, method: SourceClassMethod, context: CorrespondenceContext, facet: FactFacet
    ) -> EvidenceReference:
        return context.reference(
            method.owner_declaration_id,
            method.declaration_id,
            MemberCoordinate(NamedMemberCoordinate(name=method.name)),
            facet,
        )

    def parameters(self, method: SourceClassMethod, context: CorrespondenceContext) -> RuleProjectionResult:
        reference = self.reference(method, context, FactFacet.PARAMETERS)
        if not self.eligibility.supported(FactFacet.PARAMETERS, context.capture.capabilities()):
            return context.unresolved(
                context.provenance(reference),
                (UnverifiedReason.EXTRACTION_UNSUPPORTED,),
                "The producer cannot establish parameters.",
            )
        names: list[str] = []
        for parameter in method.parameters:
            if (
                parameter.kind == SourceParameterKind.UNSUPPORTED
                or parameter.binding.kind != SourceParameterBindingKind.NAMED
            ):
                return context.unresolved(
                    context.provenance(reference),
                    (UnverifiedReason.UNSUPPORTED_SOURCE_FORM,),
                    "The operation lacks a complete ordered sequence of parameter names.",
                )
            names.append(parameter.binding.name)
        return context.established(
            reference, FactValue(ParametersFact(names=tuple(names))), context.provenance(reference)
        )

    def result(self, method: SourceClassMethod, context: CorrespondenceContext) -> RuleProjectionResult:
        reference = self.reference(method, context, FactFacet.RESULT)
        site = self.reference(method, context, FactFacet.RESULT_TYPE)
        use = TypeUse(method.return_type, site, ())
        if use.node().form.kind == SourceTypeKind.NO_RESULT:
            proof = context.provenance(reference)
            coverage = context.capture.code_map.code_map.producer.extractor.type_forms[SourceTypeKind.NO_RESULT]
            if coverage != CapabilityStatus.SUPPORTED:
                return context.unresolved(
                    proof, (UnverifiedReason.EXTRACTION_UNSUPPORTED,), "The producer lacks no-result support."
                )
            reasons = self.eligibility.limitations(use, context.capture.capabilities())
            if reasons:
                return context.unresolved(proof, reasons, "The no-result declaration has insufficient evidence.")
            return context.established(reference, FactValue(ResultFact(has_value=False)), proof)
        resolved = self.structure.project(use, context)
        origin = EvidenceContext(context.inputs).provenance(resolved.established, resolved.unresolved)
        proof = context.derived_provenance(reference, origin.rules, origin.nominal_binding_ids, ())
        if resolved.unresolved:
            presence = context.unresolved(
                proof,
                tuple(sorted({item.reason for item in resolved.unresolved})),
                "The observation does not establish a mapped value or an explicit no-result contract.",
            )
            return RuleProjectionResult((), (*presence.unresolved, *resolved.unresolved))
        (value,) = resolved.established
        presence = context.established(reference, FactValue(ResultFact(has_value=True)), proof)
        return RuleProjectionResult((*presence.established, value), ())
