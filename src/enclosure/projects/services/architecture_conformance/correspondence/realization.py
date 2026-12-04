from abc import ABC, abstractmethod
from dataclasses import dataclass
from hashlib import sha256

from wireup import injectable

from .....shared.contracts.assertions import ArchitectureAssertionKind
from .....shared.contracts.correspondence import CorrespondenceContext, UnverifiedReason
from .....shared.contracts.evidence import DeclarationCoordinate, FactFacet, MemberCoordinate
from .....shared.contracts.realization import (
    AdmissibleRealizations,
    RealizationKind,
    RealizationProvenance,
    RealizationRequirementReference,
    RealizationResult,
    UniversalRequirements,
    UnsupportedRealization,
)
from .....shared.contracts.structure import ResultRequirementKind
from .....shared.contracts.universal import TypeReference
from ....errors import UnsupportedCorrespondenceProfile
from .catalogue.model import CorrespondenceRule
from .catalogue.service import CorrespondenceCatalogue
from .rules.model import DirectionalSupportKind
from .rules.realization.resolver import TypeRealizationResolver


class RealizationPlanner(ABC):
    @abstractmethod
    def plan(self, requirements: UniversalRequirements, context: CorrespondenceContext) -> RealizationResult: ...


@injectable(as_type=RealizationPlanner)
@dataclass(frozen=True)
class ProfileRealizationPlanner(RealizationPlanner, TypeRealizationResolver):
    catalogue: CorrespondenceCatalogue

    def empty(self, digest: str, context: CorrespondenceContext) -> RealizationResult:
        return RealizationResult(
            AdmissibleRealizations(
                requirements_digest=digest,
                provenance=RealizationProvenance(
                    configuration_digest=context.configuration_digest,
                    model_revision=context.model.revision,
                    profiles=(context.profile,),
                    rules=(),
                    nominal_binding_ids=(),
                ),
                candidates=(),
            )
        )

    def unsupported(self, result: RealizationResult, reason: UnverifiedReason) -> RealizationResult:
        return RealizationResult(
            UnsupportedRealization(
                requirements_digest=result.root.requirements_digest,
                provenance=result.root.provenance,
                reasons=(reason,),
            )
        )

    def rules(self, context: CorrespondenceContext) -> tuple[CorrespondenceRule, ...]:
        profile = self.catalogue.get(context.profile)
        return (
            *profile.rules,
            *(
                self.catalogue.nominal(binding, len(context.model.resolve(binding.universal_identity).parameters))
                for binding in context.nominal_bindings
                if binding.profile == context.profile and binding.source.scope_key == context.scope.key
            ),
        )

    def finish(
        self,
        result: RealizationResult,
        required: frozenset[RealizationRequirementReference],
        context: CorrespondenceContext,
    ) -> RealizationResult:
        used = result.root.provenance.rules
        bindings = tuple(
            binding.id
            for binding in context.nominal_bindings
            if binding.profile == context.profile
            and binding.source.scope_key == context.scope.key
            and self.catalogue.nominal(
                binding, len(context.model.resolve(binding.universal_identity).parameters)
            ).revision
            in used
        )
        result = result.with_provenance(result.root.provenance.include((), bindings))
        value = result.root
        if value.kind == RealizationKind.UNSUPPORTED:
            return result
        candidates = (
            value.candidates
            if value.kind == RealizationKind.ADMISSIBLE
            else tuple(candidate for choice in value.choices for candidate in choice.candidates)
        )
        if required - {candidate.requirement for candidate in candidates}:
            return self.unsupported(result, UnverifiedReason.NO_APPLICABLE_RULE)
        return result

    def plan(self, requirements: UniversalRequirements, context: CorrespondenceContext) -> RealizationResult:
        initial = self.empty(requirements.digest, context)
        try:
            profile = self.catalogue.get(context.profile)
        except UnsupportedCorrespondenceProfile:
            return self.unsupported(initial, UnverifiedReason.UNSUPPORTED_PROFILE)
        if not profile.applicable(context.scope):
            return self.unsupported(initial, UnverifiedReason.UNKNOWN_LANGUAGE_VERSION)
        required = {request.requirement for request in requirements.type_requests()}
        required.update(
            RealizationRequirementReference(
                assertion=assertion.reference(),
                facet=FactFacet.RESULT,
                member=MemberCoordinate(DeclarationCoordinate()),
            )
            for document in requirements.assertions
            if (assertion := document.root).kind == ArchitectureAssertionKind.METHOD
            and assertion.operation.result.root.kind == ResultRequirementKind.NO_VALUE
        )
        results = tuple(
            rule.realization.root.rule.plan(requirements, context, self)
            for rule in self.rules(context)
            if rule.realization.root.kind == DirectionalSupportKind.SUPPORTED
        )
        return self.finish(initial.merge(results), frozenset(required), context)

    def resolve(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
    ) -> RealizationResult:
        initial = self.empty(sha256(reference.model_dump_json().encode()).hexdigest(), context)
        try:
            profile = self.catalogue.get(context.profile)
        except UnsupportedCorrespondenceProfile:
            return self.unsupported(initial, UnverifiedReason.UNSUPPORTED_PROFILE)
        if not profile.applicable(context.scope):
            return self.unsupported(initial, UnverifiedReason.UNKNOWN_LANGUAGE_VERSION)
        results = tuple(
            rule.realization.root.rule.plan_type(reference, requirement, context, self)
            for rule in self.rules(context)
            if rule.realization.root.kind == DirectionalSupportKind.SUPPORTED
        )
        return self.finish(initial.merge(results), frozenset((requirement,)), context)
