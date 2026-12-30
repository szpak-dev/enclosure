from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.guidance import GuidanceSource

from ...content.model import RecordSnapshot
from ...records.service import RecordService


@injectable
@dataclass(frozen=True)
class RecordReaderAdapter:
    records: RecordService

    def guidance_source(self, record_id: str, label: str) -> GuidanceSource:
        return self.records.guidance_source(record_id, label)

    def require(self, record_id: str) -> None:
        self.records.get(record_id)

    def read(self, record_id: str) -> RecordSnapshot:
        return self.records.current_snapshot(record_id)

    def rank(self, query: str, record_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(record.id for record in self.records.search(query, len(record_ids), record_ids))
