from dataclasses import dataclass

from modwire.application import SourceTypeKind, SourceTypeNode, SourceTypeObservation
from wireup import injectable

from enclosure.diagrams.services.contracts.structure.model import ArchitectureTypeReference

from .model import (
    ArchitectureDifferenceDocument,
    ArchitectureFindingDocument,
    ArchitectureMismatchFinding,
    ArchitectureMissingTypeFinding,
    ArchitectureTypeDifference,
    ArchitectureUnsupportedTypeFinding,
)


@injectable
@dataclass(frozen=True)
class ArchitectureTypeComparator:
    def compare(
        self,
        assertion_id: str,
        coordinate: str,
        expected: ArchitectureTypeReference,
        observed: SourceTypeObservation,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        findings: list[ArchitectureFindingDocument] = []
        pending: list[tuple[ArchitectureTypeReference, SourceTypeNode, str]] = [(expected, observed.root, coordinate)]
        while pending:
            expected_node, observed_node, location = pending.pop()
            form = observed_node.form
            if form.kind == SourceTypeKind.ABSENT:
                findings.append(
                    ArchitectureFindingDocument(
                        ArchitectureMissingTypeFinding(
                            assertion_id=assertion_id,
                            coordinate=location,
                            expected=expected_node,
                            observed=observed_node,
                        )
                    )
                )
            elif form.kind == SourceTypeKind.NAMED:
                if expected_node.name != form.name or len(expected_node.arguments) != len(observed_node.children):
                    findings.append(
                        ArchitectureFindingDocument(
                            ArchitectureMismatchFinding(
                                assertion_id=assertion_id,
                                differences=(
                                    ArchitectureDifferenceDocument(
                                        ArchitectureTypeDifference(
                                            coordinate=location, expected=expected_node, observed=observed_node
                                        )
                                    ),
                                ),
                            )
                        )
                    )
                pending.extend(
                    (expected_argument, observed_argument, f"{location}.arguments[{position}]")
                    for position, (expected_argument, observed_argument) in enumerate(
                        zip(expected_node.arguments, observed_node.children, strict=False)
                    )
                )
            else:
                findings.append(
                    ArchitectureFindingDocument(
                        ArchitectureUnsupportedTypeFinding(
                            assertion_id=assertion_id, coordinate=location, observed=observed
                        )
                    )
                )
        return tuple(findings)
