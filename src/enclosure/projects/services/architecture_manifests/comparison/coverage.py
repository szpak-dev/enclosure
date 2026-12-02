from dataclasses import dataclass
from pathlib import PurePosixPath

from modwire.application import CapabilityStatus, FactCapability, SourceSymbolKind
from wireup import injectable

from ...architecture_contracts.model import ArchitectureContractCoverage
from ...reports.model import ArchitectureCodeMapObservation
from ..assertions.model import ArchitectureAssertionKind
from ..model import ArchitectureContractManifest
from .model import ArchitectureFindingDocument, ArchitectureUnexpectedFinding, ArchitectureUnverifiedFinding


@injectable
@dataclass(frozen=True)
class ArchitectureObservationCoverageEvaluator:
    def evaluate(
        self, manifest: ArchitectureContractManifest, observation: ArchitectureCodeMapObservation
    ) -> tuple[ArchitectureFindingDocument, ...]:
        capabilities = observation.code_map.code_map.producer.capabilities
        supported = {coverage.capability for coverage in capabilities if coverage.status == CapabilityStatus.SUPPORTED}
        findings: list[ArchitectureFindingDocument] = []
        for unit in manifest.units:
            kinds = {document.root.kind for document in unit.assertions}
            required = {FactCapability.SOURCES}
            if ArchitectureAssertionKind.CLASS in kinds or unit.coverage == ArchitectureContractCoverage.CLOSED:
                required.update((FactCapability.SYMBOLS, FactCapability.DECLARATION_KINDS))
            if ArchitectureAssertionKind.PROPERTY in kinds:
                required.update((FactCapability.ATTRIBUTES, FactCapability.TYPE_REFERENCES))
            if ArchitectureAssertionKind.METHOD in kinds:
                required.update((FactCapability.CALLABLES, FactCapability.PARAMETERS, FactCapability.TYPE_REFERENCES))
            for capability in sorted(required - supported):
                findings.append(
                    ArchitectureFindingDocument(
                        ArchitectureUnverifiedFinding(
                            coordinate=f"{unit.key}:{capability.value}",
                            capabilities=tuple(
                                coverage for coverage in capabilities if coverage.capability == capability
                            ),
                        )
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
