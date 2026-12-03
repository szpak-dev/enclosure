from dataclasses import dataclass

from wireup import injectable

from .....diagrams.contracts.structure.requirements import (
    ClassStructureContract,
    OperationContract,
    ParameterContract,
    PropertyContract,
    ResultNotAsserted,
    ResultRequirement,
    TypeNotAsserted,
    TypeRequirement,
)
from .....diagrams.contracts.structure.selection import DiagramFacet, DiagramMemberKind
from ....errors import ProjectsError
from ...architecture_contracts.model import ArchitectureContractDiagramContract, ArchitectureContractUnitContract
from ..assertions.model import (
    ArchitectureAssertionDocument,
    ClassAssertion,
    ClassAssertionReference,
    MethodAssertion,
    PropertyAssertion,
)


@injectable
@dataclass(frozen=True)
class ClassSignatureCompiler:
    def compile(
        self,
        unit: ArchitectureContractUnitContract,
        diagram: ArchitectureContractDiagramContract,
        structure: ClassStructureContract,
    ) -> tuple[ArchitectureAssertionDocument, ...]:
        assertions: list[ArchitectureAssertionDocument] = []
        selected = tuple(item for item in unit.omitted_facets if item.coordinate.diagram_id == diagram.diagram_id)
        coordinates = {item.coordinate for item in selected}
        if len(coordinates) != len(selected):
            raise ProjectsError("Duplicate omitted diagram facet.")
        consumed = set()
        for view in structure.views:
            declaration = view.declaration
            owner = ClassAssertionReference(
                unit_key=unit.key,
                diagram_id=diagram.diagram_id,
                element_id=view.element_id,
            )
            assertions.append(
                ArchitectureAssertionDocument(
                    ClassAssertion(
                        unit_key=unit.key,
                        diagram_id=diagram.diagram_id,
                        element_id=view.element_id,
                        identity=declaration.identity,
                        name=declaration.name,
                    )
                )
            )
            properties = list(declaration.properties)
            operations = list(declaration.operations)
            for omitted in selected:
                coordinate = omitted.coordinate
                if coordinate.class_element_id != view.element_id:
                    continue
                if coordinate.diagram_revision != diagram.diagram_revision:
                    raise ProjectsError("Omitted facet belongs to a stale diagram revision.")
                member = coordinate.member.root
                if member.kind == DiagramMemberKind.PROPERTY:
                    if coordinate.facet != DiagramFacet.TYPE:
                        raise ProjectsError("A property omission must select its type.")
                    matches = [i for i, prop in enumerate(properties) if prop.name == member.name]
                    if len(matches) != 1:
                        raise ProjectsError("Omitted property does not exist unambiguously.")
                    index = matches[0]
                    properties[index] = PropertyContract(name=member.name, type=TypeRequirement(TypeNotAsserted()))
                elif member.kind == DiagramMemberKind.OPERATION:
                    if coordinate.facet != DiagramFacet.RESULT or member.position >= len(operations):
                        raise ProjectsError("Invalid operation result omission.")
                    operation = operations[member.position]
                    if operation.name != member.name:
                        raise ProjectsError("Omitted operation name does not match its position.")
                    operations[member.position] = OperationContract(
                        position=operation.position,
                        name=operation.name,
                        parameters=operation.parameters,
                        result=ResultRequirement(ResultNotAsserted()),
                    )
                else:
                    if coordinate.facet != DiagramFacet.TYPE or member.operation_position >= len(operations):
                        raise ProjectsError("Invalid parameter type omission.")
                    operation = operations[member.operation_position]
                    if (
                        member.position >= len(operation.parameters)
                        or operation.parameters[member.position].name != member.name
                    ):
                        raise ProjectsError("Omitted parameter does not match its position and name.")
                    parameters = list(operation.parameters)
                    parameters[member.position] = ParameterContract(
                        position=member.position, name=member.name, type=TypeRequirement(TypeNotAsserted())
                    )
                    operations[member.operation_position] = OperationContract(
                        position=operation.position,
                        name=operation.name,
                        parameters=tuple(parameters),
                        result=operation.result,
                    )
                consumed.add(coordinate)
            for prop in properties:
                assertions.append(
                    ArchitectureAssertionDocument(
                        PropertyAssertion(
                            owner=owner,
                            name=prop.name,
                            type=prop.type,
                        )
                    )
                )
            for operation in operations:
                assertions.append(
                    ArchitectureAssertionDocument(
                        MethodAssertion(
                            owner=owner,
                            operation=operation,
                        )
                    )
                )
        if consumed != coordinates:
            raise ProjectsError("Omitted facet references a class absent from the accepted diagram.")
        return tuple(assertions)
