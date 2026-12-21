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
        scopes = {scope.key: scope for scope in unit.correspondence.scopes}
        class_keys = {(declaration.diagram_id, declaration.element_id) for declaration in classes}
        placements: set[tuple[str, str]] = set()
        for placement in unit.placements:
            class_key = (placement.class_diagram_id, placement.class_element_id)
            file_key = (placement.tree_diagram_id, placement.file_element_id)
            if class_key not in class_keys:
                raise ProjectsError(
                    f"Unit {unit.key!r} has no class {placement.class_element_id!r} "
                    f"in ClassDiagram {placement.class_diagram_id!r}."
                )
            if file_key not in file_paths:
                raise ProjectsError(
                    f"Unit {unit.key!r} has no file {placement.file_element_id!r} "
                    f"in TreeView {placement.tree_diagram_id!r}."
                )
            if placement.scope_key not in scopes:
                raise ProjectsError(
                    f"Unit {unit.key!r} places class {placement.class_element_id!r} in ClassDiagram "
                    f"{placement.class_diagram_id!r} under unknown language scope {placement.scope_key!r}."
                )
            if not file_paths[file_key].is_within(scopes[placement.scope_key].root):
                raise ProjectsError(
                    f"Unit {unit.key!r} places file {placement.file_element_id!r} in TreeView "
                    f"{placement.tree_diagram_id!r} outside language scope {placement.scope_key!r}."
                )
            if class_key in placements:
                raise ProjectsError(
                    f"Unit {unit.key!r} has multiple placements for class {placement.class_element_id!r} "
                    f"in ClassDiagram {placement.class_diagram_id!r}."
                )
            placements.add(class_key)
        if missing := class_keys - placements:
            diagram_id, element_id = min(missing)
            raise ProjectsError(
                f"Unit {unit.key!r} is missing a placement for class {element_id!r} in ClassDiagram {diagram_id!r}."
            )
        return unit.placements
