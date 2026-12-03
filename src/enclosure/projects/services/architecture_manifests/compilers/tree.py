from dataclasses import dataclass

from wireup import injectable

from .....diagrams.contracts.structure.requirements import TreeStructureContract
from ....errors import ProjectsError
from ...architecture_contracts.model import ArchitectureContractDiagramContract, ArchitectureContractUnitContract
from ..assertions.model import FileAssertion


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
