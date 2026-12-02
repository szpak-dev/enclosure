from dataclasses import dataclass

from modwire.application import SourceTypeAbsent, SourceTypeKind, SourceTypeReference, SourceTypeUnsupported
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
        observed: SourceTypeReference | SourceTypeAbsent | SourceTypeUnsupported,
    ) -> tuple[ArchitectureFindingDocument, ...]:
        if observed.kind == SourceTypeKind.ABSENT:
            return (
                ArchitectureFindingDocument(
                    ArchitectureMissingTypeFinding(
                        assertion_id=assertion_id, coordinate=coordinate, expected=expected, observed=observed
                    )
                ),
            )
        if observed.kind == SourceTypeKind.UNSUPPORTED:
            return (
                ArchitectureFindingDocument(
                    ArchitectureUnsupportedTypeFinding(
                        assertion_id=assertion_id, coordinate=coordinate, observed=observed
                    )
                ),
            )
        findings: list[ArchitectureFindingDocument] = []
        if expected.name != observed.name or len(expected.arguments) != len(observed.arguments):
            findings.append(
                ArchitectureFindingDocument(
                    ArchitectureMismatchFinding(
                        assertion_id=assertion_id,
                        differences=(
                            ArchitectureDifferenceDocument(
                                ArchitectureTypeDifference(coordinate=coordinate, expected=expected, observed=observed)
                            ),
                        ),
                    )
                )
            )
        for position, (expected_argument, observed_argument) in enumerate(
            zip(expected.arguments, observed.arguments, strict=False)
        ):
            findings.extend(
                self.compare(assertion_id, f"{coordinate}.arguments[{position}]", expected_argument, observed_argument)
            )
        return tuple(findings)
