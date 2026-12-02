from dataclasses import dataclass

from wireup import injectable

from enclosure.diagrams.services.contracts.structure.model import ClassStructureContract

from ....errors import ProjectsError
from ...architecture_contracts.model import ArchitectureContractDiagramContract, ArchitectureContractUnitContract
from ..assertions.model import ArchitectureAssertionDocument, ClassAssertion, MethodAssertion, PropertyAssertion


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
        for declaration in structure.classes:
            owner_id = f"{unit.key}:{diagram.diagram_id}:{declaration.element_id}"
            assertions.append(
                ArchitectureAssertionDocument(
                    ClassAssertion(
                        id=owner_id,
                        unit_key=unit.key,
                        diagram_id=diagram.diagram_id,
                        element_id=declaration.element_id,
                        name=declaration.name,
                    )
                )
            )
            if len({method.name for method in declaration.methods}) != len(declaration.methods):
                raise ProjectsError(f"Class {declaration.name!r} has ambiguous method declarations.")
            for property in declaration.properties:
                assertions.append(
                    ArchitectureAssertionDocument(
                        PropertyAssertion(
                            id=f"{owner_id}:property:{property.name}",
                            unit_key=unit.key,
                            owner_id=owner_id,
                            name=property.name,
                            type=property.type,
                        )
                    )
                )
            for method in declaration.methods:
                assertions.append(
                    ArchitectureAssertionDocument(
                        MethodAssertion(
                            id=f"{owner_id}:method:{method.name}",
                            unit_key=unit.key,
                            owner_id=owner_id,
                            name=method.name,
                            parameters=method.parameters,
                            return_type=method.return_type,
                        )
                    )
                )
        return tuple(assertions)
