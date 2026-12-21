from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureInventory
from .....shared.contracts.assertions import ArchitectureAssertionKind
from .....shared.contracts.comparison import ArchitectureFindingDocument, ArchitectureMissingFinding, AssertionStatus
from .....shared.contracts.correspondence import UnverifiedReason
from .....shared.contracts.evidence import (
    FactValue,
    InventoryCompleteness,
    NameFact,
    ProjectionResult,
    SourceEvidence,
)
from .....shared.contracts.manifest import ArchitectureContractManifestUnit
from ..comparison.types import ArchitectureTypeComparator
from .model import ArchitectureBindingResolution, ArchitectureClassBinding, ArchitectureFileBinding


@injectable
@dataclass(frozen=True)
class ArchitectureBindingResolver:
    types: ArchitectureTypeComparator

    def resolve(
        self,
        unit: ArchitectureContractManifestUnit,
        inventory: ArchitectureInventory,
        evidence: SourceEvidence,
        projection: ProjectionResult,
    ) -> ArchitectureBindingResolution:
        files: list[ArchitectureFileBinding] = []
        classes: list[ArchitectureClassBinding] = []
        findings: list[ArchitectureFindingDocument] = []
        coordinates = unit.coordinates()
        file_ids = {
            (item.diagram_id, item.element_id): item.reference()
            for document in unit.assertions
            if (item := document.root).kind == ArchitectureAssertionKind.FILE
        }
        placements = {(item.class_diagram_id, item.class_element_id): item for item in unit.placements}
        for document in unit.assertions:
            assertion = document.root
            if assertion.kind != ArchitectureAssertionKind.FILE:
                continue
            scope = assertion.file_scope(inventory)
            filesystem = evidence.filesystems_by_scope[scope]
            coordinate = assertion.coordinate(scope)
            entries = filesystem.entries_by_path
            if assertion.path in entries:
                files.append(
                    ArchitectureFileBinding(
                        assertion_reference=assertion.reference(),
                        coordinate=coordinate,
                        observed_file=entries[assertion.path],
                    )
                )
                continue
            if filesystem.inventory.completeness == InventoryCompleteness.COMPLETE:
                findings.append(
                    ArchitectureFindingDocument(
                        ArchitectureMissingFinding(
                            assertion_reference=assertion.reference(),
                            coordinate=coordinate,
                            provenance=projection.provenance((), ()),
                            inventory=filesystem.inventory,
                        )
                    )
                )
                continue
            findings.extend(
                self.types.unknown(
                    assertion.reference(),
                    coordinate,
                    projection.provenance((), ()),
                    UnverifiedReason.INCOMPLETE_INVENTORY,
                    "The accepted file scan policy does not establish absence of this regular file.",
                ).findings
            )
        bound_files = {binding.assertion_reference for binding in files}
        for document in unit.assertions:
            assertion = document.root
            if assertion.kind != ArchitectureAssertionKind.CLASS:
                continue
            coordinate = coordinates[assertion.reference()]
            placement = placements[(assertion.diagram_id, assertion.element_id)]
            file_id = file_ids[(placement.tree_diagram_id, placement.file_element_id)]
            if file_id not in bound_files:
                findings.extend(
                    self.types.unknown(
                        assertion.reference(),
                        coordinate,
                        projection.provenance((), ()),
                        UnverifiedReason.PARENT_NOT_BOUND,
                        "The class's exact declared file is not bound.",
                    ).findings
                )
                continue
            evaluation = self.types.fact(
                assertion.reference(), coordinate, FactValue(NameFact(name=assertion.name)), projection
            )
            findings.extend(evaluation.findings)
            if evaluation.receipts[0].status == AssertionStatus.VERIFIED:
                classes.append(
                    ArchitectureClassBinding(
                        assertion_reference=assertion.reference(),
                        identity=assertion.identity,
                        coordinate=coordinate,
                        facts=projection.facts_at(coordinate),
                    )
                )
        return ArchitectureBindingResolution(files=tuple(files), classes=tuple(classes), findings=tuple(findings))
