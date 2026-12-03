from abc import ABC, abstractmethod

from modwire.application import (
    SourceDeclaration,
    SourceFile,
    SourceParameterKind,
    SourceScopeKind,
    SourceTypeKind,
    SourceTypeNode,
)

from .......diagrams.contracts.structure.model import ModelIdentity, TypeReference
from .......diagrams.contracts.structure.path import RelativeSourcePath
from ....evidence.model import (
    CorrespondenceProvenance,
    EstablishedFact,
    EvidenceReference,
    FactFacet,
    FactValue,
    LanguageObservationScope,
    MemberCoordinate,
    NamedMemberCoordinate,
    ObservationIdentity,
    ObservationScope,
    ParameterCoordinate,
    SourceEvidence,
    StructuralCoordinate,
    TypeFact,
    UniversalFact,
    UnresolvedFact,
)
from ...model import CorrespondenceContext, SourceNameSelectorKind, SourceTypeSelector, UnverifiedReason
from .model import RuleProjected, RuleProjectionResult
from .resolver import TypeProjectionResolver


class ProjectionRule(ABC):
    @abstractmethod
    def project(
        self, evidence: SourceEvidence, context: CorrespondenceContext, resolver: TypeProjectionResolver
    ) -> RuleProjectionResult: ...

    @abstractmethod
    def project_type(
        self,
        node: SourceTypeNode,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
        resolver: TypeProjectionResolver,
    ) -> RuleProjectionResult: ...

    def selected(self, node: SourceTypeNode, selector: SourceTypeSelector) -> bool:
        if node.form.kind != selector.kind:
            return False
        names = selector.names.root
        if names.kind == SourceNameSelectorKind.UNNAMEDSOURCEFORM:
            return node.form.kind != SourceTypeKind.NAMED
        if node.form.kind != SourceTypeKind.NAMED:
            return False
        return names.kind == SourceNameSelectorKind.ANYSOURCENAME or node.form.name in names.names

    def provenance(
        self, reference: EvidenceReference, evidence: SourceEvidence, context: CorrespondenceContext
    ) -> CorrespondenceProvenance:
        return CorrespondenceProvenance(
            inputs=evidence.inputs,
            profiles=(context.profile,),
            rules=(),
            nominal_binding_ids=(),
            source_evidence=(reference,),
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
                        provenance=self.provenance(reference, evidence, context),
                    ),
                ),
            )
        )

    def typed(
        self,
        target: ModelIdentity,
        arguments: tuple[TypeReference, ...],
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
        children: tuple[CorrespondenceProvenance, ...] = (),
    ) -> RuleProjectionResult:
        value = TypeReference(declaration=target, arguments=arguments)
        if not context.model.resolve(target).arity.accepts(len(arguments)):
            return self.unresolved(
                reference,
                evidence,
                context,
                UnverifiedReason.ASSERTED_FACT_LOSS,
                "Observed generic arguments do not satisfy the mapped universal declaration's arity.",
            )
        provenances = (self.provenance(reference, evidence, context), *children)
        provenance = CorrespondenceProvenance(
            inputs=evidence.inputs,
            profiles=tuple(
                sorted({p for item in provenances for p in item.profiles}, key=lambda p: p.model_dump_json())
            ),
            rules=tuple(sorted({r for item in provenances for r in item.rules}, key=lambda r: r.model_dump_json())),
            nominal_binding_ids=tuple(sorted({id for item in provenances for id in item.nominal_binding_ids})),
            source_evidence=tuple(
                sorted(
                    {ref for item in provenances for ref in item.source_evidence}, key=lambda ref: ref.model_dump_json()
                )
            ),
        )
        return RuleProjectionResult(
            RuleProjected(
                unresolved=(),
                established=(
                    EstablishedFact(
                        fact=UniversalFact(coordinate=reference.coordinate, value=FactValue(TypeFact(reference=value))),
                        provenance=provenance,
                    ),
                ),
            )
        )

    def owners(self, declaration: SourceDeclaration, file: SourceFile) -> tuple[str, ...]:
        names = [declaration.name]
        scope = declaration.placement.lexical_scope
        owners = {
            item.declaration_id: (item.name, item.placement.lexical_scope)
            for item in (
                *file.declarations,
                *file.canonical_callables(),
                *file.values,
                *(prop for owner in file.declarations for prop in owner.properties),
            )
        }
        owners.update(
            {
                item.declaration_id: (item.declaration_id.qualified_name, item.placement.lexical_scope)
                for item in (
                    *file.namespaces,
                    *file.callable_aliases,
                    *(signature for owner in file.declarations for signature in owner.signatures),
                )
            }
        )
        while scope.kind != SourceScopeKind.FILE:
            if scope.kind == SourceScopeKind.BLOCK:
                scope = scope.container
                continue
            name, scope = owners[scope.declaration_id]
            names.insert(0, name)
        return tuple(names)

    def type_sites(
        self, evidence: SourceEvidence, context: CorrespondenceContext
    ) -> tuple[tuple[SourceTypeNode, EvidenceReference], ...]:
        sites: list[tuple[SourceTypeNode, EvidenceReference]] = []
        for capture in evidence.captures:
            if capture.scope.key != context.scope.key:
                continue
            for file in capture.code_map.code_map.extraction.files.values():
                path = capture.scope.root.join(RelativeSourcePath(file.file_id))
                for declaration in file.declarations:
                    owners = self.owners(declaration, file)
                    for prop in declaration.properties:
                        coordinate = StructuralCoordinate(
                            scope=ObservationScope(LanguageObservationScope(scope_key=context.scope.key)),
                            path=path,
                            owners=owners,
                            member=MemberCoordinate(NamedMemberCoordinate(name=prop.name)),
                            facet=FactFacet.PROPERTY_TYPE,
                        )
                        sites.append(
                            (
                                prop.type.root,
                                EvidenceReference(
                                    capture_digest=capture.revision.digest,
                                    coordinate=coordinate,
                                    observation=ObservationIdentity(prop.declaration_id),
                                ),
                            )
                        )
                    for method in (*declaration.methods, *declaration.abstract_methods):
                        coordinate = StructuralCoordinate(
                            scope=ObservationScope(LanguageObservationScope(scope_key=context.scope.key)),
                            path=path,
                            owners=owners,
                            member=MemberCoordinate(NamedMemberCoordinate(name=method.name)),
                            facet=FactFacet.RESULT_TYPE,
                        )
                        sites.append(
                            (
                                method.return_type.root,
                                EvidenceReference(
                                    capture_digest=capture.revision.digest,
                                    coordinate=coordinate,
                                    observation=ObservationIdentity(method.declaration_id),
                                ),
                            )
                        )
                        for position, parameter in enumerate(method.parameters):
                            if parameter.kind == SourceParameterKind.UNSUPPORTED:
                                continue
                            coordinate = StructuralCoordinate(
                                scope=ObservationScope(LanguageObservationScope(scope_key=context.scope.key)),
                                path=path,
                                owners=owners,
                                member=MemberCoordinate(ParameterCoordinate(operation=method.name, position=position)),
                                facet=FactFacet.PARAMETER_TYPE,
                            )
                            sites.append(
                                (
                                    parameter.type.root,
                                    EvidenceReference(
                                        capture_digest=capture.revision.digest,
                                        coordinate=coordinate,
                                        observation=ObservationIdentity(method.declaration_id),
                                    ),
                                )
                            )
        return tuple(sites)
