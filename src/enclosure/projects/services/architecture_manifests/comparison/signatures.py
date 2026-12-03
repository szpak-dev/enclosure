from dataclasses import dataclass

from wireup import injectable

from .....diagrams.contracts.structure.requirements import ResultRequirementKind, TypeRequirementKind
from ...architecture_conformance.correspondence.model import UnverifiedReason
from ...architecture_conformance.evidence.model import (
    FactFacet,
    FactValue,
    MemberCoordinate,
    NameFact,
    ParameterCoordinate,
    ParametersFact,
    ProjectionResult,
    ResultFact,
    StructuralCoordinate,
    TypeFact,
)
from ..assertions.model import ArchitectureAssertionKind, ArchitectureAssertionReference
from ..bindings.model import ArchitectureBindingResolution
from ..model import ArchitectureContractManifest
from .model import ArchitectureFindingDocument, AssertionReceipt, AssertionStatus, StructuralEvaluation
from .types import ArchitectureTypeComparator


@injectable
@dataclass(frozen=True)
class ArchitectureSignatureComparator:
    types: ArchitectureTypeComparator

    def compare(
        self,
        manifest: ArchitectureContractManifest,
        bindings: ArchitectureBindingResolution,
        projection: ProjectionResult,
    ) -> StructuralEvaluation:
        owners = {binding.assertion_reference for binding in bindings.classes}
        receipts: list[AssertionReceipt] = []
        findings: list[ArchitectureFindingDocument] = []
        for unit in manifest.units:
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
                                FactValue(TypeFact(reference=assertion.type.root.reference)),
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
                                (parameter_coordinate, FactValue(TypeFact(reference=parameter.type.root.reference)))
                            )
                    if operation.result.root.kind != ResultRequirementKind.NOT_ASSERTED:
                        requirements.append(
                            (
                                coordinate.at(FactFacet.RESULT, coordinate.member),
                                FactValue(
                                    ResultFact(has_value=operation.result.root.kind == ResultRequirementKind.VALUE)
                                ),
                            )
                        )
                    if operation.result.root.kind == ResultRequirementKind.VALUE:
                        requirements.append(
                            (
                                coordinate.at(FactFacet.RESULT_TYPE, coordinate.member),
                                FactValue(TypeFact(reference=operation.result.root.type)),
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

    def omitted(self, manifest: ArchitectureContractManifest) -> tuple[StructuralCoordinate, ...]:
        omitted: list[StructuralCoordinate] = []
        for unit in manifest.units:
            coordinates = unit.coordinates()
            for document in unit.assertions:
                assertion = document.root
                coordinate = coordinates[assertion.reference()]
                if (
                    assertion.kind == ArchitectureAssertionKind.PROPERTY
                    and assertion.type.root.kind == TypeRequirementKind.NOT_ASSERTED
                ):
                    omitted.append(coordinate.at(FactFacet.PROPERTY_TYPE, coordinate.member))
                elif assertion.kind == ArchitectureAssertionKind.METHOD:
                    for parameter in assertion.operation.parameters:
                        if parameter.type.root.kind == TypeRequirementKind.NOT_ASSERTED:
                            omitted.append(
                                coordinate.at(
                                    FactFacet.PARAMETER_TYPE,
                                    MemberCoordinate(
                                        ParameterCoordinate(
                                            operation=assertion.operation.name, position=parameter.position
                                        )
                                    ),
                                )
                            )
                    if assertion.operation.result.root.kind == ResultRequirementKind.NOT_ASSERTED:
                        omitted.extend(
                            (
                                coordinate.at(FactFacet.RESULT, coordinate.member),
                                coordinate.at(FactFacet.RESULT_TYPE, coordinate.member),
                            )
                        )
        return tuple(sorted(omitted, key=lambda coordinate: coordinate.model_dump_json()))
