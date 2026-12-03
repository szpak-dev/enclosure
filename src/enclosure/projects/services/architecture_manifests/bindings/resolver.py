from dataclasses import dataclass

from wireup import injectable

from ...architecture_conformance.correspondence.model import UnverifiedReason
from ...architecture_conformance.evidence.model import (
    ContentDigestKind,
    FactValue,
    FilesystemEntryKind,
    FilesystemObservation,
    NameFact,
    ProjectionResult,
)
from ..assertions.model import ArchitectureAssertionKind
from ..comparison.model import ArchitectureFindingDocument, AssertionStatus
from ..comparison.types import ArchitectureTypeComparator
from ..model import ArchitectureContractManifest
from .model import ArchitectureBindingResolution, ArchitectureClassBinding, ArchitectureFileBinding


@injectable
@dataclass(frozen=True)
class ArchitectureBindingResolver:
    types: ArchitectureTypeComparator

    def resolve(
        self,
        manifest: ArchitectureContractManifest,
        filesystem: FilesystemObservation,
        projection: ProjectionResult,
    ) -> ArchitectureBindingResolution:
        files: list[ArchitectureFileBinding] = []
        classes: list[ArchitectureClassBinding] = []
        findings: list[ArchitectureFindingDocument] = []
        entries = {entry.path: entry for entry in filesystem.entries}
        for unit in manifest.units:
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
                if assertion.path in entries:
                    entry = entries[assertion.path]
                    if (
                        entry.kind == FilesystemEntryKind.REGULAR_FILE
                        and entry.content_digest.root.kind == ContentDigestKind.KNOWNCONTENTDIGEST
                    ):
                        files.append(
                            ArchitectureFileBinding(assertion_reference=assertion.reference(), observed_file=entry)
                        )
                        continue
                findings.extend(
                    self.types.unknown(
                        assertion.reference(),
                        coordinates[assertion.reference()],
                        projection.provenance((), ()),
                        UnverifiedReason.PATH_UNAVAILABLE
                        if assertion.path in entries
                        else UnverifiedReason.INCOMPLETE_INVENTORY,
                        "Modwire's language-scoped inventory does not establish this regular source file.",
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
                    facts = tuple(
                        item
                        for item in projection.established
                        if item.fact.coordinate.scope == coordinate.scope
                        and item.fact.coordinate.path == coordinate.path
                        and item.fact.coordinate.owners == coordinate.owners
                    )
                    classes.append(
                        ArchitectureClassBinding(
                            assertion_reference=assertion.reference(),
                            identity=assertion.identity,
                            coordinate=coordinate,
                            facts=facts,
                        )
                    )
        return ArchitectureBindingResolution(files=tuple(files), classes=tuple(classes), findings=tuple(findings))
