from collections.abc import Iterator
from dataclasses import dataclass

from modwire.application import InventoryStatus, SourceClassMethod, SourceParameterKind
from wireup import injectable

from ......shared.contracts.correspondence import UnverifiedReason
from ......shared.contracts.evidence import (
    DeclarationCoordinate,
    EvidenceReference,
    FactFacet,
    FactValue,
    InventoryCompleteness,
    InventoryEvidence,
    MemberCoordinate,
    NamedMemberCoordinate,
    NameFact,
    ParameterCoordinate,
    ProjectionResult,
    StructuralCoordinate,
    TypeUse,
)
from ......shared.contracts.path import RelativeSourcePath
from ..catalogue.model import CorrespondenceContext
from ..rules.projection.model import RuleProjectionResult
from .eligibility import EvidenceEligibility
from .signature import SignatureCorrespondence
from .structure import StructuralTypeCorrespondence


@injectable
@dataclass(frozen=True)
class RuleProjectionEvaluator:
    eligibility: EvidenceEligibility
    structure: StructuralTypeCorrespondence
    signatures: SignatureCorrespondence

    def resolve(self, use: TypeUse, context: CorrespondenceContext) -> RuleProjectionResult:
        return self.structure.project(use, context)

    def evaluate(self, context: CorrespondenceContext) -> ProjectionResult:
        index = context.capture.index
        inventories = [
            self.inventory(
                context.scope.root,
                StructuralCoordinate(
                    scope=context.observation_scope,
                    path=context.scope.root.join(path),
                    owners=(),
                    member=MemberCoordinate(DeclarationCoordinate()),
                    facet=FactFacet.DECLARATION_NAME,
                ),
                status == InventoryStatus.COMPLETE,
                context,
            )
            for path, status in index.inventories.items()
        ]
        results: list[RuleProjectionResult] = []
        for declaration in index.declarations:
            owner = declaration.declaration_id
            member = MemberCoordinate(DeclarationCoordinate())
            reference = context.reference(owner, owner, member, FactFacet.DECLARATION_NAME)
            results.append(self.name(reference, declaration.name, context))
            inventory = declaration.inventory
            for facet, complete in (
                (FactFacet.PROPERTY_NAME, inventory.properties.status == InventoryStatus.COMPLETE),
                (
                    FactFacet.OPERATION_NAME,
                    inventory.methods.status == inventory.abstract_methods.status == InventoryStatus.COMPLETE,
                ),
            ):
                inventories.append(
                    self.inventory(context.scope.root, reference.coordinate.at(facet, member), complete, context)
                )
            for prop in index.properties(owner):
                location = MemberCoordinate(NamedMemberCoordinate(name=prop.name))
                name = context.reference(owner, prop.declaration_id, location, FactFacet.PROPERTY_NAME)
                results.append(self.name(name, prop.name, context))
                site = context.reference(owner, prop.declaration_id, location, FactFacet.PROPERTY_TYPE)
                results.append(self.resolve(TypeUse(prop.type, site, ()), context))
            for method in index.methods(owner):
                results.extend(self.operation(method, context))
        return ProjectionResult(
            inputs=context.inputs,
            established=tuple(fact for result in results for fact in result.established),
            unresolved=tuple(item for result in results for item in result.unresolved),
            inventories=tuple(inventories),
        )

    def operation(self, method: SourceClassMethod, context: CorrespondenceContext) -> Iterator[RuleProjectionResult]:
        name = self.signatures.reference(method, context, FactFacet.OPERATION_NAME)
        yield self.name(name, method.name, context)
        yield self.signatures.parameters(method, context)
        for position, parameter in enumerate(method.parameters):
            reference = context.reference(
                method.owner_declaration_id,
                method.declaration_id,
                MemberCoordinate(ParameterCoordinate(operation=method.name, position=position)),
                FactFacet.PARAMETER_TYPE,
            )
            if parameter.kind == SourceParameterKind.UNSUPPORTED:
                yield self.unsupported(reference, context)
            else:
                yield self.resolve(TypeUse(parameter.type, reference, ()), context)
        yield self.signatures.result(method, context)

    def name(self, reference: EvidenceReference, name: str, context: CorrespondenceContext) -> RuleProjectionResult:
        if not self.eligibility.supported(reference.coordinate.facet, context.capture.capabilities()):
            return self.unsupported(reference, context)
        return context.established(reference, FactValue(NameFact(name=name)), context.provenance(reference))

    def unsupported(self, reference: EvidenceReference, context: CorrespondenceContext) -> RuleProjectionResult:
        return context.unresolved(
            context.provenance(reference),
            (UnverifiedReason.EXTRACTION_UNSUPPORTED,),
            "The producer did not establish this facet.",
        )

    def inventory(
        self, root: RelativeSourcePath, coordinate: StructuralCoordinate, complete: bool, context: CorrespondenceContext
    ) -> InventoryEvidence:
        proven = complete and self.eligibility.supported(coordinate.facet, context.capture.capabilities())
        return InventoryEvidence(
            root=root,
            coordinate=coordinate,
            exclusions=(),
            completeness=InventoryCompleteness.COMPLETE if proven else InventoryCompleteness.INCOMPLETE,
            reasons=() if proven else (UnverifiedReason.INCOMPLETE_INVENTORY,),
        )
