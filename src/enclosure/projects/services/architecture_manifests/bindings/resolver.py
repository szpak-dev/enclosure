from dataclasses import dataclass

from modwire.application import CapabilityStatus, FactCapability, InventoryStatus, SourceSymbolKind
from wireup import injectable

from ...reports.model import ArchitectureCodeMapObservation
from ..assertions.model import ArchitectureAssertionKind
from ..comparison.model import ArchitectureDuplicateFinding, ArchitectureFindingDocument, ArchitectureMissingFinding
from ..model import ArchitectureContractManifest
from .model import ArchitectureBindingResolution, ArchitectureClassBinding, ArchitectureFileBinding


@injectable
@dataclass(frozen=True)
class ArchitectureBindingResolver:
    def resolve(
        self, manifest: ArchitectureContractManifest, observation: ArchitectureCodeMapObservation
    ) -> ArchitectureBindingResolution:
        files: list[ArchitectureFileBinding] = []
        classes: list[ArchitectureClassBinding] = []
        findings: list[ArchitectureFindingDocument] = []
        supported = {
            coverage.capability
            for coverage in observation.code_map.code_map.producer.capabilities
            if coverage.status == CapabilityStatus.SUPPORTED
        }
        observed_files = tuple(observation.code_map.code_map.extraction.files.values())
        for unit in manifest.units:
            declared_files = {
                (document.root.diagram_id, document.root.element_id): document.root
                for document in unit.assertions
                if document.root.kind == ArchitectureAssertionKind.FILE
            }
            placements = {
                (placement.class_diagram_id, placement.class_element_id): placement for placement in unit.placements
            }
            bound_files: dict[str, ArchitectureFileBinding] = {}
            for assertion in declared_files.values():
                matches = tuple(file for file in observed_files if file.file_id == assertion.path)
                if len(matches) == 0:
                    if FactCapability.SOURCES in supported:
                        findings.append(
                            ArchitectureFindingDocument(
                                ArchitectureMissingFinding(assertion_id=assertion.id, coordinate=assertion.path)
                            )
                        )
                elif len(matches) > 1:
                    findings.append(
                        ArchitectureFindingDocument(
                            ArchitectureDuplicateFinding(
                                assertion_id=assertion.id, observed_ids=tuple(file.file_id for file in matches)
                            )
                        )
                    )
                else:
                    binding = ArchitectureFileBinding(assertion_id=assertion.id, observed_file=matches[0])
                    files.append(binding)
                    bound_files[assertion.id] = binding
            for document in unit.assertions:
                assertion = document.root
                if assertion.kind != ArchitectureAssertionKind.CLASS:
                    continue
                placement = placements[(assertion.diagram_id, assertion.element_id)]
                file = declared_files[(placement.tree_diagram_id, placement.file_element_id)]
                if file.id not in bound_files:
                    continue
                declarations = tuple(
                    declaration
                    for declaration in bound_files[file.id].observed_file.declarations
                    if declaration.name == assertion.name
                    and declaration.kind
                    in (
                        SourceSymbolKind.CLASS,
                        SourceSymbolKind.ABSTRACT_CLASS,
                        SourceSymbolKind.RECORD,
                        SourceSymbolKind.ENUM,
                    )
                )
                if len(declarations) == 0:
                    if bound_files[file.id].observed_file.inventory.declarations.status in (
                        InventoryStatus.COMPLETE,
                        InventoryStatus.NOT_APPLICABLE,
                    ):
                        findings.append(
                            ArchitectureFindingDocument(
                                ArchitectureMissingFinding(
                                    assertion_id=assertion.id, coordinate=f"{file.path}::{assertion.name}"
                                )
                            )
                        )
                elif len(declarations) > 1:
                    findings.append(
                        ArchitectureFindingDocument(
                            ArchitectureDuplicateFinding(
                                assertion_id=assertion.id,
                                observed_ids=tuple(item.declaration_id.canonical() for item in declarations),
                            )
                        )
                    )
                else:
                    classes.append(ArchitectureClassBinding(assertion_id=assertion.id, observed_class=declarations[0]))
        return ArchitectureBindingResolution(files=tuple(files), classes=tuple(classes), findings=tuple(findings))
