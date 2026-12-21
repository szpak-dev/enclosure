from dataclasses import dataclass
from itertools import pairwise
from pathlib import PurePosixPath
from posixpath import pardir

from wireup import injectable

from ....shared.contracts.architecture import ArchitectureContractCoverage, ArchitectureInventory
from ....shared.contracts.assertions import ArchitectureAssertionKind
from ....shared.contracts.correspondence import LanguageScope
from ....shared.contracts.manifest import ArchitectureContractManifestUnit
from ...errors import ProjectsError


@injectable
@dataclass(frozen=True)
class ArchitectureInventoryValidator:
    def validate(self, inventory: ArchitectureInventory, units: tuple[ArchitectureContractManifestUnit, ...]) -> None:
        self.validate_roots(inventory)
        self.validate_scopes(inventory, units)
        self.validate_exclusions(inventory)
        for unit in units:
            self.validate_unit(inventory, unit)

    def validate_roots(self, inventory: ArchitectureInventory) -> None:
        if len({root.key for root in inventory.roots}) != len(inventory.roots):
            raise ProjectsError("Inventory root keys must be unique.")
        roots = sorted(inventory.roots, key=lambda root: PurePosixPath(root.source_root.root))
        for parent, child in pairwise(roots):
            if child.source_root.is_within(parent.source_root):
                raise ProjectsError(f"Inventory roots {parent.key!r} and {child.key!r} overlap.")
        if inventory.coverage == ArchitectureContractCoverage.CLOSED and inventory.file_scan_policy.excluded_patterns:
            raise ProjectsError("Closed coverage requires unfiltered file observation.")

    def validate_scopes(
        self, inventory: ArchitectureInventory, units: tuple[ArchitectureContractManifestUnit, ...]
    ) -> None:
        scopes: dict[str, LanguageScope] = {}
        for unit in units:
            for scope in unit.correspondence.scopes:
                if scope.key in scopes and scopes[scope.key] != scope:
                    raise ProjectsError(f"Language scope {scope.key!r} has conflicting definitions.")
                scopes[scope.key] = scope
        if scopes.keys() != {key for root in inventory.roots for key in root.scope_keys}:
            raise ProjectsError("The inventory must govern exactly the published language scopes.")
        for root in inventory.roots:
            languages: set[str] = set()
            for key in root.scope_keys:
                scope = scopes[key]
                if scope.root != root.source_root:
                    raise ProjectsError(f"Language scope {key!r} must cover its exact inventory root.")
                if scope.language in languages:
                    raise ProjectsError(f"Root {root.key!r} has competing scopes for language {scope.language!r}.")
                languages.add(scope.language)
                if inventory.coverage == ArchitectureContractCoverage.CLOSED and scope.scan_policy.excluded_patterns:
                    raise ProjectsError(f"Closed coverage requires unfiltered language scope {key!r}.")

    def validate_exclusions(self, inventory: ArchitectureInventory) -> None:
        if len(inventory.directory_names) != len(inventory.excluded_directories):
            raise ProjectsError("Excluded directory names must be unique.")
        for name in inventory.directory_names:
            if not PurePosixPath(name).name or name == pardir:
                raise ProjectsError("An excluded directory must name a single directory.")
        for root in inventory.roots:
            if not inventory.directory_names.isdisjoint(PurePosixPath(root.source_root.root).parts):
                raise ProjectsError(f"Inventory root {root.key!r} cannot be excluded.")
        exclusions = sorted(inventory.exclusions, key=lambda item: PurePosixPath(item.path.root))
        for exclusion in exclusions:
            if exclusion.path == inventory.root_for(exclusion.path).source_root:
                raise ProjectsError("A coverage exclusion cannot exclude an entire inventory root.")
        for parent, child in pairwise(exclusions):
            if child.path.is_within(parent.path):
                raise ProjectsError("Inventory path exclusions must be disjoint.")
        if len(inventory.asset_paths) != len(inventory.file_only):
            raise ProjectsError("File-only assets must have unique paths.")
        for path in inventory.asset_paths:
            if path == inventory.root_for(path).source_root or inventory.excludes(path):
                raise ProjectsError(f"File-only asset {path.root!r} must be a governed file.")

    def validate_unit(self, inventory: ArchitectureInventory, unit: ArchitectureContractManifestUnit) -> None:
        files = sorted(
            (item.root for item in unit.assertions if item.root.kind == ArchitectureAssertionKind.FILE),
            key=lambda file: PurePosixPath(file.path.root),
        )
        for parent, child in pairwise(files):
            if child.path.is_within(parent.path):
                raise ProjectsError(
                    f"Unit {unit.key!r} has conflicting file declarations. "
                    f"TreeView {parent.diagram_id!r} element {parent.element_id!r} declares {parent.path.root!r} "
                    f"and TreeView {child.diagram_id!r} element {child.element_id!r} declares {child.path.root!r}."
                )
        for file in files:
            if file.path == inventory.root_for(file.path).source_root or inventory.excludes(file.path):
                raise ProjectsError(f"Declared file {file.path.root!r} must be a governed file.")
        for placement in unit.placements:
            if inventory.is_file_only(unit.files_by_element[placement.tree_diagram_id, placement.file_element_id]):
                raise ProjectsError(f"Class {placement.class_element_id!r} cannot be placed in a file-only asset.")
