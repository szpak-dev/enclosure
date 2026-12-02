from dataclasses import dataclass
from pathlib import PurePosixPath

from wireup import injectable

from enclosure.diagrams.services.contracts.structure.model import TreeStructureContract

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
        paths: set[str] = set()
        assertions: list[FileAssertion] = []
        for file in structure.files:
            path = str(PurePosixPath(unit.source_root) / file.path)
            if path in paths:
                raise ProjectsError(f"Architecture contract has duplicate file path {path!r}.")
            if any(PurePosixPath(file.path).is_relative_to(exclusion.path) for exclusion in unit.exclusions):
                raise ProjectsError(f"Declared architecture file {file.path!r} is excluded.")
            paths.add(path)
            assertions.append(
                FileAssertion(
                    id=f"{unit.key}:{diagram.diagram_id}:{file.element_id}",
                    unit_key=unit.key,
                    diagram_id=diagram.diagram_id,
                    element_id=file.element_id,
                    path=path,
                )
            )
        return tuple(assertions)
