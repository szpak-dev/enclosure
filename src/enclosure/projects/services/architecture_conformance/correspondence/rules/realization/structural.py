from dataclasses import dataclass
from itertools import product

from .......shared.contracts.correspondence import (
    ArraySourceRepresentation,
    CorrespondenceContext,
    NamedSourceRepresentation,
    ProductSourceRepresentation,
    RuleRevision,
    SourceRepresentation,
    SourceRepresentationKind,
)
from .......shared.contracts.realization import (
    AdmissibleRealizations,
    RealizationChoice,
    RealizationKind,
    RealizationRequirementReference,
    RealizationResult,
    RequiredRealizationChoice,
    UniversalRequirements,
    UnsupportedRealization,
)
from .......shared.contracts.universal import ModelIdentity, TypeReference
from ......errors import ProjectsError
from .resolver import TypeRealizationResolver
from .rule import RealizationRule


@dataclass(frozen=True)
class StructuralRealizationRule(RealizationRule):
    source: SourceRepresentation
    target: ModelIdentity
    revision: RuleRevision

    def plan(
        self,
        requirements: UniversalRequirements,
        context: CorrespondenceContext,
        resolver: TypeRealizationResolver,
    ) -> RealizationResult:
        return self.merge(
            requirements.digest,
            context,
            tuple(
                self.plan_type(request.reference, request.requirement, context, resolver)
                for request in requirements.type_requests
                if request.requirement.in_scope(context.scope)
            ),
        )

    def plan_type(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
        resolver: TypeRealizationResolver,
    ) -> RealizationResult:
        digest = self.digest({"requirement": requirement.model_dump_json(), "type": reference.model_dump_json()})
        if reference.declaration != self.target:
            return self.empty(digest, context)
        results = tuple(resolver.resolve(argument, requirement, context) for argument in reference.arguments)
        reasons = {
            reason
            for result in results
            if result.root.kind == RealizationKind.UNSUPPORTED
            for reason in result.root.reasons
        }
        if self.source.root.kind == SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION:
            reasons.add(self.source.root.reason)
        if reasons:
            merged = self.merge(digest, context, results)
            return RealizationResult(
                UnsupportedRealization(
                    requirements_digest=digest,
                    provenance=merged.root.provenance,
                    reasons=tuple(sorted(reasons)),
                )
            )
        arguments: list[tuple[SourceRepresentation, ...]] = []
        for result in results:
            value = result.root
            if value.kind == RealizationKind.ADMISSIBLE:
                arguments.append(tuple(candidate.representation for candidate in value.candidates))
            elif value.kind == RealizationKind.CHOICE:
                arguments.append(
                    tuple(candidate.representation for choice in value.choices for candidate in choice.candidates)
                )
        candidates = tuple(
            self.candidate(requirement, self.substitute(self.source, combination))
            for combination in product(*arguments)
        )
        merged = self.merge(digest, context, results)
        provenance = merged.root.provenance.include((self.revision,), ())
        if len(candidates) > 1:
            return RealizationResult(
                RequiredRealizationChoice(
                    requirements_digest=digest,
                    provenance=provenance,
                    choices=(RealizationChoice(requirement=requirement, candidates=candidates),),
                )
            )
        return RealizationResult(
            AdmissibleRealizations(
                requirements_digest=digest,
                provenance=provenance,
                candidates=candidates,
            )
        )

    def substitute(
        self,
        source: SourceRepresentation,
        arguments: tuple[SourceRepresentation, ...],
    ) -> SourceRepresentation:
        value = source.root
        if value.kind == SourceRepresentationKind.TYPEARGUMENTSOURCEREPRESENTATION:
            return arguments[value.position]
        if value.kind == SourceRepresentationKind.NAMEDSOURCEREPRESENTATION:
            return SourceRepresentation(
                NamedSourceRepresentation(
                    name=value.name,
                    arguments=tuple(self.substitute(item, arguments) for item in value.arguments),
                )
            )
        if value.kind == SourceRepresentationKind.ARRAYSOURCEREPRESENTATION:
            return SourceRepresentation(
                ArraySourceRepresentation(element=self.substitute(value.element, arguments), rank=value.rank)
            )
        if value.kind == SourceRepresentationKind.PRODUCTSOURCEREPRESENTATION:
            return SourceRepresentation(
                ProductSourceRepresentation(elements=tuple(self.substitute(item, arguments) for item in value.elements))
            )
        if value.kind == SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION:
            raise ProjectsError("Unsupported source template cannot produce a realization candidate.")
        return source
