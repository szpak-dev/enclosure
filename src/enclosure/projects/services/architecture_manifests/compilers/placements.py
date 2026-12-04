from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureClassPlacement, ArchitectureContractUnitContract
from .....shared.contracts.assertions import ClassAssertion, FileAssertion
from ....errors import ProjectsError


@injectable
@dataclass(frozen=True)
class ArchitectureClassPlacementCompiler:
    def compile(
        self,
        unit: ArchitectureContractUnitContract,
        files: tuple[FileAssertion, ...],
        classes: tuple[ClassAssertion, ...],
    ) -> tuple[ArchitectureClassPlacement, ...]:
        file_paths = {(file.diagram_id, file.element_id): file.path for file in files}
        file_keys = set(file_paths)
        scopes = {scope.key: scope for scope in unit.correspondence.scopes}
        class_keys = {(declaration.diagram_id, declaration.element_id) for declaration in classes}
        placements: set[tuple[str, str]] = set()
        for placement in unit.placements:
            class_key = (placement.class_diagram_id, placement.class_element_id)
            file_key = (placement.tree_diagram_id, placement.file_element_id)
            if class_key not in class_keys or file_key not in file_keys:
                raise ProjectsError("Class placement must reference an exact class and file in its contract unit.")
            if placement.scope_key not in scopes:
                raise ProjectsError("Class placement references an unknown language scope.")
            if not file_paths[file_key].is_within(scopes[placement.scope_key].root):
                raise ProjectsError("Class placement lies outside its language scope.")
            if class_key in placements:
                raise ProjectsError("Class placement must uniquely identify a class declaration in its source file.")
            placements.add(class_key)
        if placements != class_keys:
            raise ProjectsError("Every declared class requires an explicit accepted file placement.")
        return unit.placements
