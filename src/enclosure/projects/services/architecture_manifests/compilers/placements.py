from dataclasses import dataclass

from wireup import injectable

from ....errors import ProjectsError
from ...architecture_contracts.model import ArchitectureClassPlacement, ArchitectureContractUnitContract
from ..assertions.model import ClassAssertion, FileAssertion


@injectable
@dataclass(frozen=True)
class ArchitectureClassPlacementCompiler:
    def compile(
        self,
        unit: ArchitectureContractUnitContract,
        files: tuple[FileAssertion, ...],
        classes: tuple[ClassAssertion, ...],
    ) -> tuple[ArchitectureClassPlacement, ...]:
        file_keys = {(file.diagram_id, file.element_id) for file in files}
        class_keys = {(declaration.diagram_id, declaration.element_id): declaration.name for declaration in classes}
        placements: set[tuple[str, str]] = set()
        names: set[tuple[str, str, str]] = set()
        for placement in unit.placements:
            class_key = (placement.class_diagram_id, placement.class_element_id)
            file_key = (placement.tree_diagram_id, placement.file_element_id)
            if class_key not in class_keys or file_key not in file_keys:
                raise ProjectsError("Class placement must reference an exact class and file in its contract unit.")
            name_key = (*file_key, class_keys[class_key])
            if class_key in placements or name_key in names:
                raise ProjectsError("Class placement must uniquely identify a class declaration in its source file.")
            placements.add(class_key)
            names.add(name_key)
        if placements != set(class_keys):
            raise ProjectsError("Every declared class requires an explicit accepted file placement.")
        return unit.placements
