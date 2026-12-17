from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.architecture import ArchitectureContractUnitContract
from ....shared.contracts.assertions import (
    ArchitectureAssertionDocument,
    ArchitectureAssertionKind,
    ClassAssertion,
    CoverageAssertion,
    FileAssertion,
)
from ....shared.contracts.manifest import ArchitectureContractManifestUnit, ArchitectureDiagramRevision
from ....shared.contracts.universal import StructuralDiagramKind
from ...errors import ProjectsError
from ..adapters.diagrams import DiagramStructureAdapter
from .compilers.classes import ClassSignatureCompiler
from .compilers.placements import ArchitectureClassPlacementCompiler
from .compilers.tree import TreeStructureCompiler


@injectable
@dataclass(frozen=True)
class ArchitectureContractCompiler:
    diagrams: DiagramStructureAdapter
    tree: TreeStructureCompiler
    classes: ClassSignatureCompiler
    placements: ArchitectureClassPlacementCompiler

    def compile(
        self, units: tuple[ArchitectureContractUnitContract, ...]
    ) -> tuple[ArchitectureContractManifestUnit, ...]:
        compiled: list[ArchitectureContractManifestUnit] = []
        for unit in units:
            class_diagram_ids = {
                diagram.diagram_id for diagram in unit.diagrams if diagram.kind == StructuralDiagramKind.CLASS_DIAGRAM
            }
            if {item.coordinate.diagram_id for item in unit.omitted_facets} - class_diagram_ids:
                raise ProjectsError("Omitted facet must reference a ClassDiagram in its accepted contract unit.")
            assertions: list[ArchitectureAssertionDocument] = []
            files: list[FileAssertion] = []
            classes: list[ClassAssertion] = []
            for diagram in unit.diagrams:
                if diagram.kind == StructuralDiagramKind.TREE_VIEW:
                    files.extend(self.tree.compile(unit, diagram, self.diagrams.tree(diagram)))
                else:
                    assertions.extend(
                        self.classes.compile(unit, diagram, self.diagrams.classes(diagram, unit.authoring))
                    )
            for document in assertions:
                if document.root.kind == ArchitectureAssertionKind.CLASS:
                    classes.append(document.root)
            if not files:
                raise ProjectsError(
                    f"Architecture contract unit {unit.key!r} requires at least one declared TreeView file."
                )
            if not classes:
                raise ProjectsError(
                    f"Architecture contract unit {unit.key!r} requires at least one ClassDiagram declaration."
                )
            placements = self.placements.compile(unit, tuple(files), tuple(classes))
            assertions.extend(ArchitectureAssertionDocument(file) for file in files)
            assertions.append(
                ArchitectureAssertionDocument(
                    CoverageAssertion(
                        unit_key=unit.key,
                        coverage=unit.coverage,
                        root=unit.source_root,
                    )
                )
            )
            compiled.append(
                ArchitectureContractManifestUnit(
                    key=unit.key,
                    source_root=unit.source_root,
                    file_scan_policy=unit.file_scan_policy,
                    coverage=unit.coverage,
                    correspondence=unit.correspondence,
                    authoring=unit.authoring,
                    omitted_facets=unit.omitted_facets,
                    diagram_revisions=tuple(
                        ArchitectureDiagramRevision(
                            diagram_id=diagram.diagram_id, diagram_revision=diagram.diagram_revision
                        )
                        for diagram in unit.diagrams
                    ),
                    placements=placements,
                    exclusions=unit.exclusions,
                    assertions=tuple(
                        sorted(assertions, key=lambda assertion: assertion.root.reference().model_dump_json())
                    ),
                )
            )
        return tuple(compiled)
