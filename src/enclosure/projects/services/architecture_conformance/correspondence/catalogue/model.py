from dataclasses import dataclass
from functools import cached_property

from modwire.application import DeclarationIdentity, FactCapability
from pydantic import JsonValue

from ......shared.contracts.correspondence import (
    ExactSourceNames,
    LanguageScope,
    NominalCorrespondence,
    ProfileApplicability,
    ProfileRevision,
    RuleReference,
    RuleRevision,
    SourceNameReference,
    SourceVersionKind,
    UnverifiedReason,
    VersionConstraintKind,
)
from ......shared.contracts.evidence import (
    CorrespondenceProvenance,
    EstablishedFact,
    EvidenceContext,
    EvidenceReference,
    FactFacet,
    FactValue,
    LanguageObservationScope,
    MemberCoordinate,
    ObservationIdentity,
    ObservationScope,
    ScopedCodeMapObservation,
    StructuralCoordinate,
    UniversalFact,
    UnresolvedFact,
)
from ......shared.contracts.identity import ConformanceInputRevision
from ......shared.contracts.universal import ModelIdentity, UniversalContractModel
from ..rules.projection.model import RuleProjectionResult


@dataclass(frozen=True)
class CorrespondenceRuleDefinition:
    reference: RuleReference
    version: str
    configuration: JsonValue
    capabilities: tuple[FactCapability, ...]


@dataclass(frozen=True)
class TypeMapping:
    revision: RuleRevision
    source: ExactSourceNames
    target: ModelIdentity


@dataclass(frozen=True)
class CorrespondenceProfile:
    revision: ProfileRevision
    language: str
    applicability: ProfileApplicability
    mappings: tuple[TypeMapping, ...]

    def applicable(self, scope: LanguageScope) -> bool:
        if self.language != scope.language:
            return False
        for constraint, observed in (
            (self.applicability.versions.root, scope.language_version.root),
            (self.applicability.dialects.root, scope.dialect.root),
        ):
            if constraint.kind == VersionConstraintKind.SUPPORTEDVERSIONS:
                if observed.kind != SourceVersionKind.KNOWNSOURCEVERSION or observed.value not in constraint.values:
                    return False
        return True

    @cached_property
    def by_name(self) -> dict[str, tuple[TypeMapping, ...]]:
        groups: dict[str, list[TypeMapping]] = {}
        for mapping in self.mappings:
            for name in mapping.source.names:
                groups.setdefault(name, []).append(mapping)
        return {name: tuple(items) for name, items in groups.items()}


@dataclass(frozen=True)
class CorrespondenceContext:
    configuration_digest: str
    scope: LanguageScope
    profile: CorrespondenceProfile
    model: UniversalContractModel
    nominal_bindings: tuple[NominalCorrespondence, ...]
    capture: ScopedCodeMapObservation
    inputs: ConformanceInputRevision

    @cached_property
    def capture_digest(self) -> str:
        return next(item.digest for item in self.inputs.captures if item.scope_key == self.scope.key)

    @cached_property
    def nominal_bindings_by_source(self) -> dict[SourceNameReference, NominalCorrespondence]:
        return {
            binding.source: binding for binding in self.nominal_bindings if binding.source.scope_key == self.scope.key
        }

    @cached_property
    def observation_scope(self) -> ObservationScope:
        return ObservationScope(LanguageObservationScope(scope_key=self.scope.key))

    def reference(
        self, owner: DeclarationIdentity, identity: DeclarationIdentity, member: MemberCoordinate, facet: FactFacet
    ) -> EvidenceReference:
        return EvidenceReference(
            capture_digest=self.capture_digest,
            coordinate=StructuralCoordinate(
                scope=self.observation_scope,
                path=self.scope.root.join(self.capture.index.path(owner)),
                owners=self.capture.index.owners(owner),
                member=member,
                facet=facet,
            ),
            observation=ObservationIdentity(identity),
        )

    def provenance(self, reference: EvidenceReference) -> CorrespondenceProvenance:
        return self.derived_provenance(reference, (), (), ())

    def derived_provenance(
        self,
        reference: EvidenceReference,
        rules: tuple[RuleRevision, ...],
        bindings: tuple[str, ...],
        children: tuple[RuleProjectionResult, ...],
    ) -> CorrespondenceProvenance:
        origin = CorrespondenceProvenance(
            inputs=self.inputs,
            profiles=(self.profile.revision,),
            rules=rules,
            nominal_binding_ids=bindings,
            source_evidence=(reference,),
        )
        if not children:
            return origin
        nested = tuple(fact.provenance for child in children for fact in (*child.established, *child.unresolved))
        return EvidenceContext(self.inputs).merge((origin, *nested))

    def established(
        self, reference: EvidenceReference, value: FactValue, provenance: CorrespondenceProvenance
    ) -> RuleProjectionResult:
        fact = UniversalFact(coordinate=reference.coordinate, value=value)
        return RuleProjectionResult((EstablishedFact(fact=fact, provenance=provenance),), ())

    def unresolved(
        self, provenance: CorrespondenceProvenance, reasons: tuple[UnverifiedReason, ...], detail: str
    ) -> RuleProjectionResult:
        (reference,) = provenance.source_evidence
        return RuleProjectionResult(
            (),
            tuple(
                UnresolvedFact(coordinate=reference.coordinate, reason=reason, detail=detail, provenance=provenance)
                for reason in reasons
            ),
        )
