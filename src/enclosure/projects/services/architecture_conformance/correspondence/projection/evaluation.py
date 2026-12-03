from dataclasses import dataclass

from modwire.application import CapabilityStatus, FactCapability, InventoryStatus, SourceTypeKind, SourceTypeNode
from wireup import injectable

from ......diagrams.contracts.structure.path import RelativeSourcePath
from .....errors import ProjectsError, UnsupportedCorrespondenceProfile
from ...evidence.model import (
    CorrespondenceProvenance,
    DeclarationCoordinate,
    EstablishedFact,
    EvidenceReference,
    FactFacet,
    FactValueKind,
    InventoryCompleteness,
    InventoryEvidence,
    LanguageObservationScope,
    MemberCoordinate,
    ObservationScope,
    ProjectionResult,
    SourceEvidence,
    StructuralCoordinate,
    UnresolvedFact,
)
from ..catalogue.service import CorrespondenceCatalogue
from ..model import (
    CorrespondenceContext,
    ExactSourceNames,
    RuleRevision,
    SourceNameReference,
    SourceNameSelector,
    SourceTypeSelector,
    UnverifiedReason,
)
from ..rules.model import DirectionalSupportKind
from ..rules.projection.declaration import DeclarationProjectionRule
from ..rules.projection.generic import GenericTypeProjectionRule
from ..rules.projection.model import RuleProjected, RuleProjectionKind, RuleProjectionResult
from ..rules.projection.resolver import TypeProjectionResolver
from ..rules.projection.signature import SignatureProjectionRule


@injectable
@dataclass(frozen=True)
class RuleProjectionEvaluator(TypeProjectionResolver):
    catalogue: CorrespondenceCatalogue

    def provenance(
        self, evidence: SourceEvidence, context: CorrespondenceContext, references: tuple[EvidenceReference, ...]
    ) -> CorrespondenceProvenance:
        return CorrespondenceProvenance(
            inputs=evidence.inputs,
            profiles=(context.profile,),
            rules=(),
            nominal_binding_ids=(),
            source_evidence=references,
        )

    def unresolved(
        self,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
        reason: UnverifiedReason,
        detail: str,
    ) -> RuleProjectionResult:
        return RuleProjectionResult(
            RuleProjected(
                established=(),
                unresolved=(
                    UnresolvedFact(
                        coordinate=reference.coordinate,
                        reason=reason,
                        detail=detail,
                        provenance=self.provenance(evidence, context, (reference,)),
                    ),
                ),
            )
        )

    def resolve(
        self,
        node: SourceTypeNode,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
    ) -> RuleProjectionResult:
        try:
            profile = self.catalogue.get(context.profile)
        except UnsupportedCorrespondenceProfile:
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.UNSUPPORTED_PROFILE,
                "The pinned correspondence profile is unavailable in this runtime.",
            )
        if not profile.applicable(context.scope):
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.UNKNOWN_LANGUAGE_VERSION,
                "The profile's language version or dialect precondition is not established.",
            )
        established: list[EstablishedFact] = []
        unresolved: list[UnresolvedFact] = []
        captures = tuple(
            capture for capture in evidence.captures if capture.revision.digest == reference.capture_digest
        )
        if len(captures) != 1:
            raise ProjectsError("Type evidence must identify exactly one source capture.")
        supported = {
            item.capability
            for item in captures[0].code_map.code_map.producer.capabilities
            if item.status == CapabilityStatus.SUPPORTED
        }
        for rule in profile.rules:
            support = rule.projection.root
            if support.kind != DirectionalSupportKind.SUPPORTED:
                continue
            result = support.rule.project_type(node, reference, evidence, context, self).root
            if result.kind == RuleProjectionKind.NOT_APPLICABLE:
                continue
            if not set(rule.capabilities).issubset(supported):
                result = self.unresolved(
                    reference,
                    evidence,
                    context,
                    UnverifiedReason.RULE_PRECONDITION_UNPROVEN,
                    "Required producer capabilities are not established for this rule.",
                ).root
            if result.kind == RuleProjectionKind.PROJECTED:
                established.extend(
                    EstablishedFact(fact=item.fact, provenance=self.with_rule(item.provenance, rule.revision))
                    for item in result.established
                )
                unresolved.extend(
                    UnresolvedFact(
                        coordinate=item.coordinate,
                        reason=item.reason,
                        detail=item.detail,
                        provenance=self.with_rule(item.provenance, rule.revision),
                    )
                    for item in result.unresolved
                )
        if node.form.kind == SourceTypeKind.NAMED:
            source = SourceNameReference(
                scope_key=context.scope.key,
                path=reference.coordinate.path,
                owners=reference.coordinate.owners,
                name=node.form.name,
            )
            for binding in context.nominal_bindings:
                if binding.profile != context.profile or binding.source != source:
                    continue
                selector = SourceTypeSelector(
                    kind=SourceTypeKind.NAMED,
                    names=SourceNameSelector(ExactSourceNames(names=frozenset((node.form.name,)))),
                )
                result = (
                    GenericTypeProjectionRule(selector, binding.universal_identity)
                    .project_type(node, reference, evidence, context, self)
                    .root
                )
                if result.kind == RuleProjectionKind.PROJECTED:
                    established.extend(
                        EstablishedFact(
                            fact=item.fact,
                            provenance=CorrespondenceProvenance(
                                inputs=item.provenance.inputs,
                                profiles=item.provenance.profiles,
                                rules=item.provenance.rules,
                                nominal_binding_ids=tuple(sorted({*item.provenance.nominal_binding_ids, binding.id})),
                                source_evidence=item.provenance.source_evidence,
                            ),
                        )
                        for item in result.established
                    )
                    unresolved.extend(result.unresolved)
        if unresolved:
            if established:
                return self.unresolved(
                    reference,
                    evidence,
                    context,
                    UnverifiedReason.AMBIGUOUS_RULES,
                    "Applicable correspondences include unresolved competing interpretations.",
                )
            return RuleProjectionResult(RuleProjected(established=(), unresolved=tuple(unresolved)))
        if not established:
            reason = (
                UnverifiedReason.TYPE_NOT_OBSERVED
                if node.form.kind == SourceTypeKind.ABSENT
                else (
                    UnverifiedReason.NO_APPLICABLE_RULE
                    if node.form.kind == SourceTypeKind.NAMED
                    else UnverifiedReason.UNSUPPORTED_SOURCE_FORM
                )
            )
            return self.unresolved(
                reference, evidence, context, reason, "No accepted rule establishes this complete source type form."
            )
        if len({item.fact.value for item in established}) != 1:
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.AMBIGUOUS_RULES,
                "Applicable rules establish conflicting universal type identities.",
            )
        provenance = self.merge(tuple(item.provenance for item in established), evidence, context)
        return RuleProjectionResult(
            RuleProjected(
                established=(EstablishedFact(fact=established[0].fact, provenance=provenance),), unresolved=()
            )
        )

    def with_rule(self, provenance: CorrespondenceProvenance, rule: RuleRevision) -> CorrespondenceProvenance:
        return CorrespondenceProvenance(
            inputs=provenance.inputs,
            profiles=provenance.profiles,
            rules=tuple(sorted({*provenance.rules, rule}, key=lambda item: item.model_dump_json())),
            nominal_binding_ids=provenance.nominal_binding_ids,
            source_evidence=provenance.source_evidence,
        )

    def merge(
        self,
        provenances: tuple[CorrespondenceProvenance, ...],
        evidence: SourceEvidence,
        context: CorrespondenceContext,
    ) -> CorrespondenceProvenance:
        return CorrespondenceProvenance(
            inputs=evidence.inputs,
            profiles=tuple(
                sorted(
                    {profile for p in provenances for profile in p.profiles}, key=lambda item: item.model_dump_json()
                )
            ),
            rules=tuple(
                sorted({rule for p in provenances for rule in p.rules}, key=lambda item: item.model_dump_json())
            ),
            nominal_binding_ids=tuple(sorted({id for p in provenances for id in p.nominal_binding_ids})),
            source_evidence=tuple(
                sorted({ref for p in provenances for ref in p.source_evidence}, key=lambda item: item.model_dump_json())
            ),
        )

    def evaluate(self, evidence: SourceEvidence, context: CorrespondenceContext) -> ProjectionResult:
        established: list[EstablishedFact] = []
        unresolved: list[UnresolvedFact] = []
        inventories: list[InventoryEvidence] = []
        adapter = DeclarationProjectionRule()
        try:
            profile = self.catalogue.get(context.profile)
        except UnsupportedCorrespondenceProfile:
            profile_available = False
            reason = UnverifiedReason.UNSUPPORTED_PROFILE
            structural = (DeclarationProjectionRule(), SignatureProjectionRule(frozenset()))
            for rule in structural:
                result = rule.project(evidence, context, self).root
                if result.kind == RuleProjectionKind.PROJECTED:
                    unresolved.extend(
                        UnresolvedFact(
                            coordinate=item.fact.coordinate,
                            reason=reason,
                            detail="The pinned correspondence profile is unavailable.",
                            provenance=item.provenance,
                        )
                        for item in result.established
                    )
                    unresolved.extend(result.unresolved)
        else:
            profile_available = profile.applicable(context.scope)
            for rule in profile.rules:
                support = rule.projection.root
                if support.kind != DirectionalSupportKind.SUPPORTED:
                    continue
                result = support.rule.project(evidence, context, self).root
                if result.kind != RuleProjectionKind.PROJECTED:
                    continue
                for item in result.established:
                    provenance = self.with_rule(item.provenance, rule.revision)
                    capabilities = set(rule.capabilities) | self.capabilities(item.fact.coordinate.facet)
                    references = item.provenance.source_evidence
                    captures = tuple(
                        capture
                        for capture in evidence.captures
                        if any(ref.capture_digest == capture.revision.digest for ref in references)
                    )
                    supported = all(
                        capabilities.issubset(
                            {
                                entry.capability
                                for entry in capture.code_map.code_map.producer.capabilities
                                if entry.status == CapabilityStatus.SUPPORTED
                            }
                        )
                        for capture in captures
                    )
                    if profile_available and supported:
                        established.append(EstablishedFact(fact=item.fact, provenance=provenance))
                    else:
                        unresolved.append(
                            UnresolvedFact(
                                coordinate=item.fact.coordinate,
                                reason=UnverifiedReason.RULE_PRECONDITION_UNPROVEN
                                if profile_available
                                else UnverifiedReason.UNKNOWN_LANGUAGE_VERSION,
                                detail="The profile's version or required producer capability is not established.",
                                provenance=provenance,
                            )
                        )
                unresolved.extend(
                    UnresolvedFact(
                        coordinate=item.coordinate,
                        reason=item.reason,
                        detail=item.detail,
                        provenance=self.with_rule(item.provenance, rule.revision),
                    )
                    for item in result.unresolved
                )
        no_result = {
            (ref.capture_digest, ref.observation)
            for item in established
            if item.fact.value.root.kind == FactValueKind.RESULTFACT and not item.fact.value.root.has_value
            for ref in item.provenance.source_evidence
        }
        for node, reference in adapter.type_sites(evidence, context):
            if (
                reference.coordinate.facet == FactFacet.RESULT_TYPE
                and (reference.capture_digest, reference.observation) in no_result
            ):
                continue
            result = self.resolve(node, reference, evidence, context).root
            if result.kind == RuleProjectionKind.PROJECTED:
                established.extend(result.established)
                unresolved.extend(result.unresolved)
        for capture in evidence.captures:
            if capture.scope.key != context.scope.key:
                continue
            for file in capture.code_map.code_map.extraction.files.values():
                path = capture.scope.root.join(RelativeSourcePath(file.file_id))
                scope = ObservationScope(LanguageObservationScope(scope_key=context.scope.key))
                coordinate = StructuralCoordinate(
                    scope=scope,
                    path=path,
                    owners=(),
                    member=MemberCoordinate(DeclarationCoordinate()),
                    facet=FactFacet.DECLARATION_NAME,
                )
                inventories.append(
                    self.inventory(
                        context.scope.root,
                        coordinate,
                        profile_available and file.inventory.declarations.status == InventoryStatus.COMPLETE,
                    )
                )
                for declaration in file.declarations:
                    owners = adapter.owners(declaration, file)
                    for facet, complete in (
                        (FactFacet.PROPERTY_NAME, declaration.inventory.properties.status == InventoryStatus.COMPLETE),
                        (
                            FactFacet.OPERATION_NAME,
                            all(
                                item.status == InventoryStatus.COMPLETE
                                for item in (declaration.inventory.methods, declaration.inventory.abstract_methods)
                            ),
                        ),
                    ):
                        coordinate = StructuralCoordinate(
                            scope=scope,
                            path=path,
                            owners=owners,
                            member=MemberCoordinate(DeclarationCoordinate()),
                            facet=facet,
                        )
                        inventories.append(
                            self.inventory(context.scope.root, coordinate, profile_available and complete)
                        )
        return ProjectionResult(
            inputs=evidence.inputs,
            established=tuple(established),
            unresolved=tuple(unresolved),
            inventories=tuple(inventories),
        )

    def capabilities(self, facet: FactFacet) -> set[FactCapability]:
        if facet in (FactFacet.PROPERTY_NAME, FactFacet.PROPERTY_TYPE):
            return {FactCapability.ATTRIBUTES}
        if facet == FactFacet.OPERATION_NAME:
            return {FactCapability.CALLABLES}
        if facet in (FactFacet.PARAMETERS, FactFacet.PARAMETER_TYPE):
            return {FactCapability.CALLABLES, FactCapability.PARAMETERS}
        if facet in (FactFacet.RESULT, FactFacet.RESULT_TYPE):
            return {FactCapability.CALLABLES, FactCapability.TYPE_REFERENCES}
        return {FactCapability.SYMBOLS}

    def inventory(
        self, root: RelativeSourcePath, coordinate: StructuralCoordinate, complete: bool
    ) -> InventoryEvidence:
        return InventoryEvidence(
            root=root,
            coordinate=coordinate,
            exclusions=(),
            completeness=InventoryCompleteness.COMPLETE if complete else InventoryCompleteness.INCOMPLETE,
            reasons=() if complete else (UnverifiedReason.INCOMPLETE_INVENTORY,),
        )
