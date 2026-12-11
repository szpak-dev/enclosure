from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureContractDiagramContract, ArchitectureContractUnitContract
from .....shared.contracts.assertions import FileAssertion
from .....shared.contracts.structure import TreeStructureContract
from ....errors import ProjectsError


@injectable
@dataclass(frozen=True)
class TreeStructureCompiler:
    def compile(
        self,
        unit: ArchitectureContractUnitContract,
        diagram: ArchitectureContractDiagramContract,
        structure: TreeStructureContract,
    ) -> tuple[FileAssertion, ...]:
        assertions: list[FileAssertion] = []
        for file in structure.files:
            path = unit.source_root.join(file.path)
            if any(file.path.is_within(exclusion.path) for exclusion in unit.exclusions):
                raise ProjectsError(f"Declared architecture file {file.path!r} is excluded.")
            assertions.append(
                FileAssertion(
                    unit_key=unit.key,
                    diagram_id=diagram.diagram_id,
                    element_id=file.element_id,
                    path=path,
                )
            )
        return tuple(assertions)
