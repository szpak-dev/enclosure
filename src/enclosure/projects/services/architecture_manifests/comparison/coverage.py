from dataclasses import dataclass
from pathlib import PurePosixPath

from modwire.application import CapabilityStatus, FactCapability, InventoryCoverage, InventoryStatus, SourceSymbolKind
from wireup import injectable

from ...architecture_contracts.model import ArchitectureContractCoverage
from ...reports.model import ArchitectureCodeMapObservation
from ..assertions.model import ArchitectureAssertionKind
from ..bindings.model import ArchitectureBindingResolution
from ..model import ArchitectureContractManifest
from .model import (
    ArchitectureFindingDocument,
    ArchitectureInventoryUnverifiedFinding,
    ArchitectureUnexpectedFinding,
    ArchitectureUnverifiedFinding,
)


@injectable
@dataclass(frozen=True)
class ArchitectureObservationCoverageEvaluator:
    def evaluate(
        self,
        manifest: ArchitectureContractManifest,
        bindings: ArchitectureBindingResolution,
        observation: ArchitectureCodeMapObservation,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        capabilities = observation.code_map.code_map.producer.capabilities
        sources_supported = any(
            coverage.capability == FactCapability.SOURCES and coverage.status == CapabilityStatus.SUPPORTED
            for coverage in capabilities
        )
        findings: list[ArchitectureFindingDocument] = []
        inventories: dict[str, InventoryCoverage] = {}
        for unit in manifest.units:
            if not sources_supported:
                findings.append(
                    ArchitectureFindingDocument(
                        ArchitectureUnverifiedFinding(
                            coordinate=f"{unit.key}:sources",
                            capabilities=tuple(
                                coverage for coverage in capabilities if coverage.capability == FactCapability.SOURCES
                            ),
                        )
                    )
                )
            files = {
                (document.root.diagram_id, document.root.element_id): document.root.path
                for document in unit.assertions
                if document.root.kind == ArchitectureAssertionKind.FILE
            }
            class_files = {
                files[(placement.tree_diagram_id, placement.file_element_id)] for placement in unit.placements
            }
            for file in observation.code_map.code_map.extraction.files.values():
                path = PurePosixPath(file.file_id)
                governed = file.file_id in class_files
                if unit.coverage == ArchitectureContractCoverage.CLOSED and path.is_relative_to(unit.source_root):
                    relative = path.relative_to(unit.source_root)
                    governed = not any(relative.is_relative_to(exclusion.path) for exclusion in unit.exclusions)
                if governed:
                    inventories[f"{unit.key}:{file.file_id}:declarations"] = file.inventory.declarations
            property_owners = {
                document.root.owner_id
                for document in unit.assertions
                if document.root.kind == ArchitectureAssertionKind.PROPERTY
            }
            method_owners = {
                document.root.owner_id
                for document in unit.assertions
                if document.root.kind == ArchitectureAssertionKind.METHOD
            }
            for binding in bindings.classes:
                owner = binding.observed_class
                coordinate = f"{unit.key}:{owner.declaration_id.canonical()}"
                if binding.assertion_id in property_owners:
                    inventories[f"{coordinate}:properties"] = owner.inventory.properties
                if binding.assertion_id in method_owners:
                    inventories[f"{coordinate}:methods"] = owner.inventory.methods
                    inventories[f"{coordinate}:abstract_methods"] = owner.inventory.abstract_methods
        for coordinate, inventory in sorted(inventories.items()):
            if inventory.status not in (InventoryStatus.COMPLETE, InventoryStatus.NOT_APPLICABLE):
                findings.append(
                    ArchitectureFindingDocument(
                        ArchitectureInventoryUnverifiedFinding(coordinate=coordinate, inventory=inventory)
                    )
                )
        return tuple(findings)


@injectable
@dataclass(frozen=True)
class ArchitectureContractCoverageEvaluator:
    def compare(
        self, manifest: ArchitectureContractManifest, observation: ArchitectureCodeMapObservation
    ) -> tuple[ArchitectureFindingDocument, ...]:
        findings: list[ArchitectureFindingDocument] = []
        for unit in manifest.units:
            if unit.coverage != ArchitectureContractCoverage.CLOSED:
                continue
            files = {
                (document.root.diagram_id, document.root.element_id): document.root.path
                for document in unit.assertions
                if document.root.kind == ArchitectureAssertionKind.FILE
            }
            placements = {
                (placement.class_diagram_id, placement.class_element_id): files[
                    (placement.tree_diagram_id, placement.file_element_id)
                ]
                for placement in unit.placements
            }
            classes = {
                (placements[(document.root.diagram_id, document.root.element_id)], document.root.name)
                for document in unit.assertions
                if document.root.kind == ArchitectureAssertionKind.CLASS
            }
            for file in sorted(observation.code_map.code_map.extraction.files.values(), key=lambda item: item.file_id):
                path = PurePosixPath(file.file_id)
                if not path.is_relative_to(unit.source_root):
                    continue
                relative = path.relative_to(unit.source_root)
                if any(relative.is_relative_to(exclusion.path) for exclusion in unit.exclusions):
                    continue
                if file.file_id not in files.values():
                    findings.append(
                        ArchitectureFindingDocument(
                            ArchitectureUnexpectedFinding(observed_id=file.file_id, coordinate=file.file_id)
                        )
                    )
                for declaration in file.declarations:
                    if (
                        declaration.kind
                        in (
                            SourceSymbolKind.CLASS,
                            SourceSymbolKind.ABSTRACT_CLASS,
                            SourceSymbolKind.RECORD,
                            SourceSymbolKind.ENUM,
                        )
                        and (file.file_id, declaration.name) not in classes
                    ):
                        findings.append(
                            ArchitectureFindingDocument(
                                ArchitectureUnexpectedFinding(
                                    observed_id=declaration.declaration_id.canonical(),
                                    coordinate=f"{file.file_id}::{declaration.name}",
                                )
                            )
                        )
        return tuple(findings)
