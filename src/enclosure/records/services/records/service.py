from dataclasses import dataclass

from django.db.models import QuerySet
from wireup import injectable

from ...models import Record, Resource
from ..adapter.outbound.resource_validation_adapter import ResourceValidationAdapter
from ..content.model import RecordRevision, RecordSnapshot
from .embeddings import RecordsEmbeddingsService
from .model import RecordCandidate, RecordInput, RecordResourceCandidate
from .repository import RecordRepository


@injectable
@dataclass(frozen=True)
class RecordService:
    repository: RecordRepository
    resources: ResourceValidationAdapter
    embeddings: RecordsEmbeddingsService

    def create(self, data: RecordInput, schema_version: int) -> Record:
        return self.repository.create(self._candidate(data, schema_version))

    def get(self, id: str) -> Record:
        return self.repository.get(id)

    def current_snapshot(self, record_id: str) -> RecordSnapshot:
        record = self.get(record_id)
        document = self.repository.document(record)
        return RecordSnapshot(
            detail=document.detail(record.id, record.title, record.revision), resources=document.resources
        )

    def get_resource(self, record_id: str, path: str) -> Resource:
        return self.repository.get_resource(record_id, path)

    def find_all(self, offset: int, limit: int) -> QuerySet[Record]:
        return self.repository.find_all(offset, limit)

    def search(
        self,
        query: str,
        limit: int = 10,
        record_ids: tuple[str, ...] | None = None,
    ) -> list[Record]:
        return self.repository.search(self.embeddings.embed_query(query), limit, record_ids)

    def schema_version(self, current: RecordSnapshot, category_id: str, current_schema_version: int) -> int:
        if current.detail.category.id == category_id:
            return current.detail.schema_version
        return current_schema_version

    def lock_revision(self, id: str, expected_revision: int) -> Record:
        return self.repository.lock_revision(id, expected_revision)

    def update(self, id: str, data: RecordInput, schema_version: int, expected_revision: int) -> Record:
        return self.repository.replace(id, self._candidate(data, schema_version), expected_revision)

    def delete(self, id: str, expected_revision: int) -> None:
        self.repository.delete(id, expected_revision)

    def snapshot(self, id: str, revision: int) -> RecordSnapshot:
        return self.repository.snapshot(id, revision)

    def history(self, id: str, offset: int, limit: int) -> tuple[RecordRevision, ...]:
        return self.repository.history(id, offset, limit)

    def restore(self, id: str, snapshot: RecordSnapshot, expected_revision: int) -> Record:
        return self.update(id, snapshot.input, snapshot.detail.schema_version, expected_revision)

    def _candidate(self, data: RecordInput, schema_version: int) -> RecordCandidate:
        for resource in data.resources:
            self.resources.validate(
                resource.language,
                resource.path,
                resource.content,
            )
        return RecordCandidate(
            title=data.title,
            content=data.content,
            category_id=data.category_id,
            schema_version=schema_version,
            tag_ids=data.tag_ids,
            resources=tuple(
                RecordResourceCandidate(
                    path=resource.path,
                    language=resource.language,
                    content=resource.content,
                    embedding=self.embeddings.embed_resource(
                        resource.path,
                        resource.language,
                        resource.content,
                    ),
                )
                for resource in data.resources
            ),
            embedding=self.embeddings.embed_record(data.title, data.content),
        )
