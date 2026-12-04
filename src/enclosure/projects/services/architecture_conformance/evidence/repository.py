from dataclasses import dataclass

from pydantic import TypeAdapter
from wireup import injectable

from .....shared.contracts.evidence import ArchitectureEvidencePage, SourceEvidenceRecord
from .....shared.contracts.identity import ConformanceInputRevision
from ....errors import ProjectsError
from ....models import ArchitectureEvidenceDocument


@injectable
@dataclass(frozen=True)
class ArchitectureEvidenceRepository:
    def publish(self, inputs: ConformanceInputRevision, records: tuple[SourceEvidenceRecord, ...]) -> None:
        document = TypeAdapter(tuple[SourceEvidenceRecord, ...]).dump_json(records).decode()
        identity = inputs.model_dump_json()
        stored, _ = ArchitectureEvidenceDocument.objects.get_or_create(
            revision=inputs.digest, defaults={"inputs": identity, "records": document}
        )
        if stored.inputs != identity or stored.records != document:
            raise ProjectsError("Immutable conformance evidence conflicts with its existing revision.")

    def read(self, expected_revision: str, offset: int, limit: int) -> ArchitectureEvidencePage:
        try:
            stored = ArchitectureEvidenceDocument.objects.get(pk=expected_revision)
        except ArchitectureEvidenceDocument.DoesNotExist as error:
            raise ProjectsError("The requested conformance evidence revision is unavailable.") from error
        records = TypeAdapter(tuple[SourceEvidenceRecord, ...]).validate_json(stored.records)
        if offset < 0 or offset > len(records) or limit < 1:
            raise ProjectsError("Evidence offset and limit must identify a valid bounded page.")
        items = records[offset : offset + limit]
        next_offset = offset + len(items)
        return ArchitectureEvidencePage(
            revision=expected_revision,
            offset=offset,
            limit=limit,
            total=len(records),
            items=items,
            has_more=next_offset < len(records),
            next_offset=next_offset,
        )
