from dataclasses import dataclass

from modwire.application import SourceParameterBindingKind, SourceParameterKind, SourceTypeKind, SourceTypeNode

from .......shared.contracts.correspondence import CorrespondenceContext, UnverifiedReason
from .......shared.contracts.evidence import (
    EstablishedFact,
    EvidenceReference,
    FactFacet,
    FactValue,
    LanguageObservationScope,
    MemberCoordinate,
    NamedMemberCoordinate,
    NameFact,
    ObservationIdentity,
    ObservationScope,
    ParametersFact,
    ResultFact,
    SourceEvidence,
    StructuralCoordinate,
    UniversalFact,
    UnresolvedFact,
)
from .......shared.contracts.path import RelativeSourcePath
from .model import RuleNotApplicable, RuleProjected, RuleProjectionResult
from .resolver import TypeProjectionResolver
from .rule import ProjectionRule


@dataclass(frozen=True)
class SignatureProjectionRule(ProjectionRule):
    no_result_names: frozenset[str]

    def project(
        self, evidence: SourceEvidence, context: CorrespondenceContext, resolver: TypeProjectionResolver
    ) -> RuleProjectionResult:
        established: list[EstablishedFact] = []
        unresolved: list[UnresolvedFact] = []
        for capture in evidence.captures:
            if capture.scope.key != context.scope.key:
                continue
            for file in capture.code_map.code_map.extraction.files.values():
                path = capture.scope.root.join(RelativeSourcePath(file.file_id))
                for declaration in file.declarations:
                    owners = capture.declaration_owners[declaration.declaration_id]
                    for prop in declaration.properties:
                        coordinate = StructuralCoordinate(
                            scope=ObservationScope(LanguageObservationScope(scope_key=context.scope.key)),
                            path=path,
                            owners=owners,
                            member=MemberCoordinate(NamedMemberCoordinate(name=prop.name)),
                            facet=FactFacet.PROPERTY_NAME,
                        )
                        reference = EvidenceReference(
                            capture_digest=capture.revision.digest,
                            coordinate=coordinate,
                            observation=ObservationIdentity(prop.declaration_id),
                        )
                        established.append(
                            EstablishedFact(
                                fact=UniversalFact(coordinate=coordinate, value=FactValue(NameFact(name=prop.name))),
                                provenance=self.provenance(reference, evidence, context),
                            )
                        )
                    for method in (*declaration.methods, *declaration.abstract_methods):
                        base = StructuralCoordinate(
                            scope=ObservationScope(LanguageObservationScope(scope_key=context.scope.key)),
                            path=path,
                            owners=owners,
                            member=MemberCoordinate(NamedMemberCoordinate(name=method.name)),
                            facet=FactFacet.OPERATION_NAME,
                        )
                        reference = EvidenceReference(
                            capture_digest=capture.revision.digest,
                            coordinate=base,
                            observation=ObservationIdentity(method.declaration_id),
                        )
                        established.append(
                            EstablishedFact(
                                fact=UniversalFact(coordinate=base, value=FactValue(NameFact(name=method.name))),
                                provenance=self.provenance(reference, evidence, context),
                            )
                        )
                        coordinate = StructuralCoordinate(
                            scope=base.scope,
                            path=base.path,
                            owners=base.owners,
                            member=base.member,
                            facet=FactFacet.PARAMETERS,
                        )
                        parameter_reference = EvidenceReference(
                            capture_digest=reference.capture_digest,
                            coordinate=coordinate,
                            observation=reference.observation,
                        )
                        result_coordinate = StructuralCoordinate(
                            scope=base.scope,
                            path=base.path,
                            owners=base.owners,
                            member=base.member,
                            facet=FactFacet.RESULT,
                        )
                        result_reference = EvidenceReference(
                            capture_digest=reference.capture_digest,
                            coordinate=result_coordinate,
                            observation=reference.observation,
                        )
                        result_node = method.return_type.root
                        result_form = result_node.form
                        no_result = (
                            result_form.kind == SourceTypeKind.NAMED and result_form.name in self.no_result_names
                        )
                        if result_form.kind in (SourceTypeKind.ABSENT, SourceTypeKind.UNSUPPORTED):
                            unresolved.append(
                                UnresolvedFact(
                                    coordinate=result_coordinate,
                                    reason=UnverifiedReason.TYPE_NOT_OBSERVED,
                                    detail="The producer did not establish the operation's declared result.",
                                    provenance=self.provenance(result_reference, evidence, context),
                                )
                            )
                        elif no_result and result_node.children:
                            unresolved.append(
                                UnresolvedFact(
                                    coordinate=result_coordinate,
                                    reason=UnverifiedReason.RULE_PRECONDITION_UNPROVEN,
                                    detail="A no-result correspondence cannot discard source type arguments.",
                                    provenance=self.provenance(result_reference, evidence, context),
                                )
                            )
                        else:
                            established.append(
                                EstablishedFact(
                                    fact=UniversalFact(
                                        coordinate=result_coordinate,
                                        value=FactValue(ResultFact(has_value=not no_result)),
                                    ),
                                    provenance=self.provenance(result_reference, evidence, context),
                                )
                            )
                        names: list[str] = []
                        for parameter in method.parameters:
                            if parameter.kind == SourceParameterKind.UNSUPPORTED:
                                break
                            if parameter.binding.kind != SourceParameterBindingKind.NAMED:
                                break
                            names.append(parameter.binding.name)
                        if len(names) == len(method.parameters):
                            established.append(
                                EstablishedFact(
                                    fact=UniversalFact(
                                        coordinate=coordinate, value=FactValue(ParametersFact(names=tuple(names)))
                                    ),
                                    provenance=self.provenance(parameter_reference, evidence, context),
                                )
                            )
                        else:
                            unresolved.append(
                                UnresolvedFact(
                                    coordinate=coordinate,
                                    reason=UnverifiedReason.UNSUPPORTED_SOURCE_FORM,
                                    detail="Source parameters do not expose a complete ordered sequence of names.",
                                    provenance=self.provenance(parameter_reference, evidence, context),
                                )
                            )
        return RuleProjectionResult(RuleProjected(established=tuple(established), unresolved=tuple(unresolved)))

    def project_type(
        self,
        node: SourceTypeNode,
        reference: EvidenceReference,
        evidence: SourceEvidence,
        context: CorrespondenceContext,
        resolver: TypeProjectionResolver,
    ) -> RuleProjectionResult:
        return RuleProjectionResult(RuleNotApplicable())
