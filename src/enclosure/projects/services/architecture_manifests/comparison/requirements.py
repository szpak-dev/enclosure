from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureContractCoverage
from .....shared.contracts.assertions import (
    ArchitectureAssertionKind,
    ArchitectureAssertionReference,
    ClassAssertionReference,
    MethodAssertion,
    MethodAssertionReference,
    PropertyAssertion,
    PropertyAssertionReference,
)
from .....shared.contracts.comparison import AssertionRequirement, OmittedAssertion
from .....shared.contracts.evidence import (
    DeclarationCoordinate,
    FactFacet,
    FactValue,
    FilesystemScope,
    MemberCoordinate,
    NameFact,
    ObservationScope,
    ParameterCoordinate,
    ParametersFact,
    ResultFact,
    StructuralCoordinate,
)
from .....shared.contracts.manifest import ArchitectureContractManifest, ArchitectureContractManifestUnit
from .....shared.contracts.selection import DiagramMemberKind
from .....shared.contracts.structure import ResultRequirementKind, TypeRequirementKind
from .types import ArchitectureTypeComparator


@injectable
@dataclass(frozen=True)
class AssertionRequirements:
    types: ArchitectureTypeComparator

    def mandatory(self, manifest: ArchitectureContractManifest) -> tuple[AssertionRequirement, ...]:
        required: list[AssertionRequirement] = []
        for unit in manifest.units:
            coordinates = unit.coordinates()
            for document in unit.assertions:
                assertion = document.root
                reference = assertion.reference()
                locations: tuple[StructuralCoordinate, ...]
                if assertion.kind == ArchitectureAssertionKind.FILE:
                    locations = (assertion.coordinate(assertion.file_scope(manifest.inventory)),)
                elif assertion.kind == ArchitectureAssertionKind.CLASS:
                    locations = (coordinates[reference],)
                else:
                    locations = tuple(location for location, _ in self.member(unit, assertion))
                required.extend(
                    AssertionRequirement(assertion_reference=reference, coordinate=location) for location in locations
                )
        if manifest.inventory.coverage == ArchitectureContractCoverage.CLOSED:
            for coverage in manifest.coverage_assertions:
                root = coverage.root.source_root
                scope = FilesystemScope(root=root, scan_policy=manifest.inventory.file_scan_policy)
                required.append(
                    AssertionRequirement(
                        assertion_reference=coverage.reference(),
                        coordinate=StructuralCoordinate(
                            scope=ObservationScope(scope),
                            path=root,
                            owners=(),
                            member=MemberCoordinate(DeclarationCoordinate()),
                            facet=FactFacet.FILE,
                        ),
                    )
                )
        return tuple(required)

    def member(
        self, unit: ArchitectureContractManifestUnit, assertion: PropertyAssertion | MethodAssertion
    ) -> tuple[tuple[StructuralCoordinate, FactValue], ...]:
        coordinates = unit.coordinates()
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
        return tuple(requirements)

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
                locations: tuple[StructuralCoordinate, ...]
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
