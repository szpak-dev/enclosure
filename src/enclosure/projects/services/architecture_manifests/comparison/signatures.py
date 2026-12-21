from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.assertions import (
    ArchitectureAssertionKind,
    ArchitectureAssertionReference,
    ClassAssertionReference,
    MethodAssertionReference,
    PropertyAssertionReference,
)
from .....shared.contracts.comparison import (
    ArchitectureFindingDocument,
    AssertionReceipt,
    AssertionStatus,
    OmittedAssertion,
    StructuralEvaluation,
)
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import (
    FactFacet,
    FactValue,
    MemberCoordinate,
    NameFact,
    ParameterCoordinate,
    ParametersFact,
    ProjectionResult,
    ResultFact,
    StructuralCoordinate,
)
from .....shared.contracts.manifest import ArchitectureContractManifest, ArchitectureContractManifestUnit
from .....shared.contracts.selection import DiagramMemberKind
from .....shared.contracts.structure import ResultRequirementKind, TypeRequirementKind
from ..bindings.model import ArchitectureBindingResolution
from .types import ArchitectureTypeComparator


@injectable
@dataclass(frozen=True)
class ArchitectureSignatureComparator:
    types: ArchitectureTypeComparator

    def compare(
        self,
        unit: ArchitectureContractManifestUnit,
        bindings: ArchitectureBindingResolution,
        projection: ProjectionResult,
    ) -> StructuralEvaluation:
        owners = {binding.assertion_reference for binding in bindings.classes}
        receipts: list[AssertionReceipt] = []
        findings: list[ArchitectureFindingDocument] = []
        coordinates = unit.coordinates()
        for document in unit.assertions:
            assertion = document.root
            if assertion.kind not in (ArchitectureAssertionKind.PROPERTY, ArchitectureAssertionKind.METHOD):
                continue
            coordinate = coordinates[assertion.reference()]
            requirements: list[tuple[StructuralCoordinate, FactValue]] = []
            if assertion.kind == ArchitectureAssertionKind.PROPERTY:
                requirements.append((coordinate, FactValue(NameFact(name=assertion.name))))
                if assertion.type.root.kind == TypeRequirementKind.ASSERTED:
                    requirements.append(
                        (
                            coordinate.at(FactFacet.PROPERTY_TYPE, coordinate.member),
                            self.types.expected_fact(assertion.type.root.reference, unit.authoring.model),
                        )
                    )
            else:
                operation = assertion.operation
                requirements.extend(
                    (
                        (coordinate, FactValue(NameFact(name=operation.name))),
                        (
                            coordinate.at(FactFacet.PARAMETERS, coordinate.member),
                            FactValue(ParametersFact(names=tuple(p.name for p in operation.parameters))),
                        ),
                    )
                )
                for parameter in operation.parameters:
                    if parameter.type.root.kind == TypeRequirementKind.ASSERTED:
                        parameter_coordinate = coordinate.at(
                            FactFacet.PARAMETER_TYPE,
                            MemberCoordinate(
                                ParameterCoordinate(operation=operation.name, position=parameter.position)
                            ),
                        )
                        requirements.append(
                            (
                                parameter_coordinate,
                                self.types.expected_fact(parameter.type.root.reference, unit.authoring.model),
                            )
                        )
                if operation.result.root.kind != ResultRequirementKind.NOT_ASSERTED:
                    requirements.append(
                        (
                            coordinate.at(FactFacet.RESULT, coordinate.member),
                            FactValue(ResultFact(has_value=operation.result.root.kind == ResultRequirementKind.VALUE)),
                        )
                    )
                if operation.result.root.kind == ResultRequirementKind.VALUE:
                    requirements.append(
                        (
                            coordinate.at(FactFacet.RESULT_TYPE, coordinate.member),
                            self.types.expected_fact(operation.result.root.type, unit.authoring.model),
                        )
                    )
            bound = ArchitectureAssertionReference(assertion.owner) in owners
            for position, (location, expected) in enumerate(requirements):
                if bound:
                    evaluation = self.types.fact(assertion.reference(), location, expected, projection)
                else:
                    evaluation = self.types.unknown(
                        assertion.reference(),
                        location,
                        projection.provenance((), ()),
                        UnverifiedReason.PARENT_NOT_BOUND,
                        "The owning declaration or member has no unambiguous source binding.",
                    )
                if position == 0:
                    bound = bound and evaluation.receipts[0].status == AssertionStatus.VERIFIED
                receipts.extend(evaluation.receipts)
                findings.extend(evaluation.findings)
        return StructuralEvaluation(receipts=tuple(receipts), findings=tuple(findings))

    def omitted(self, manifest: ArchitectureContractManifest) -> tuple[OmittedAssertion, ...]:
        omitted: list[OmittedAssertion] = []
        for unit in manifest.units:
            coordinates = unit.coordinates()
            operations = {
                item.reference(): item.operation
                for document in unit.assertions
                if (item := document.root).kind == ArchitectureAssertionKind.METHOD
            }
            for omission in unit.omitted_facets:
                facet = omission.coordinate
                member = facet.member.root
                owner = ClassAssertionReference(
                    unit_key=unit.key, diagram_id=facet.diagram_id, element_id=facet.class_element_id
                )
                if member.kind == DiagramMemberKind.PROPERTY:
                    reference = ArchitectureAssertionReference(
                        PropertyAssertionReference(owner=owner, name=member.name)
                    )
                    coordinate = coordinates[reference]
                    locations = (coordinate.at(FactFacet.PROPERTY_TYPE, coordinate.member),)
                elif member.kind == DiagramMemberKind.PARAMETER:
                    reference = ArchitectureAssertionReference(
                        MethodAssertionReference(owner=owner, position=member.operation_position)
                    )
                    coordinate = coordinates[reference]
                    locations = (
                        coordinate.at(
                            FactFacet.PARAMETER_TYPE,
                            MemberCoordinate(
                                ParameterCoordinate(operation=operations[reference].name, position=member.position)
                            ),
                        ),
                    )
                else:
                    reference = ArchitectureAssertionReference(
                        MethodAssertionReference(owner=owner, position=member.position)
                    )
                    coordinate = coordinates[reference]
                    locations = (
                        coordinate.at(FactFacet.RESULT, coordinate.member),
                        coordinate.at(FactFacet.RESULT_TYPE, coordinate.member),
                    )
                omitted.extend(
                    OmittedAssertion(assertion_reference=reference, coordinate=location, omission=omission)
                    for location in locations
                )
        return tuple(sorted(omitted, key=OmittedAssertion.model_dump_json))
