import hashlib
import json
from dataclasses import dataclass

from django.core.exceptions import ObjectDoesNotExist
from pydantic import TypeAdapter, ValidationError
from wireup import injectable

from .....records.services.adapter.inbound.record_reader_adapter import RecordReaderAdapter
from .....shared.contracts.guidance import GuidanceSource
from ....errors import ProjectsError
from ...adapters.model import GuidanceContent, GuidanceRanking, WorkspaceGuidance, WorkspaceGuidanceResolution
from ...contracts.model import GuidanceSourceAction


@injectable
@dataclass(frozen=True)
class RecordsAdapter:
    records: RecordReaderAdapter

    def guidance_source(self, record_id: str, label: str) -> GuidanceSource:
        return self.records.guidance_source(record_id, label)

    def removed_source(self, record_id: str) -> GuidanceSource:
        try:
            record = self.records.read(record_id).detail
        except ObjectDoesNotExist as error:
            raise ProjectsError("Restore the missing guidance record before review.") from error
        label = (
            f"{GuidanceSourceAction.REMOVE.value} {record.title} · Saved version {record.revision} · Invalid guidance"
        )
        return self.guidance_source(record_id, label)

    def check_records_existence(self, record_ids: tuple[str, ...]) -> None:
        for record_id in record_ids:
            try:
                self.guidance(record_id)
            except ValidationError as error:
                raise ProjectsError("The record does not contain valid operating guidance.") from error

    def resolve_guidance(
        self,
        record_ids: tuple[str, ...],
    ) -> WorkspaceGuidanceResolution:
        if not record_ids:
            return WorkspaceGuidanceResolution(guidance=(), missing_ids=())

        guidance = []
        missing_ids = []
        for record_id in record_ids:
            try:
                record = self.guidance(record_id)
            except (ObjectDoesNotExist, ValidationError):
                missing_ids.append(record_id)
                continue
            guidance.append(record)

        return WorkspaceGuidanceResolution(
            guidance=tuple(guidance),
            missing_ids=tuple(missing_ids),
        )

    def rank_guidance(self, record_ids: tuple[str, ...], task: str) -> GuidanceRanking:
        if not record_ids:
            return GuidanceRanking(available=False, ordered_ids=())
        ordered_ids = self.records.rank(task, record_ids)
        return GuidanceRanking(available=bool(ordered_ids), ordered_ids=ordered_ids)

    def guidance(self, record_id: str) -> WorkspaceGuidance:
        snapshot = self.records.read(record_id)
        record = snapshot.detail
        content = TypeAdapter(GuidanceContent).validate_python(record.content)
        payload = {
            "id": record.id,
            "title": record.title,
            "content": record.content,
            "category_id": record.category.id,
            "schema_revision": record.schema_version,
            "resources": [resource.model_dump(mode="json") for resource in snapshot.resources],
        }
        revision = hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
        ).hexdigest()
        authority = content.get("authority") or f"record:{record.id}"
        return WorkspaceGuidance(
            id=record.id,
            title=record.title,
            summary=content.get("summary", record.title),
            authority=authority,
            revision=revision,
            record_version=record.revision,
            schema_revision=record.schema_version,
            current_schema_revision=record.category.schema_version,
            applies_when=tuple(content.get("applies_when", [])),
            guidance=tuple(content.get("guidance", [])),
            checks=tuple(content.get("checks", [])),
        )
