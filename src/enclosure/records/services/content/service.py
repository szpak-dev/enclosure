from dataclasses import dataclass
from difflib import unified_diff

from django.db import transaction
from pydantic import JsonValue
from wireup import injectable

from ....shared.contracts.actor import Actor
from ....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidanceOperation
from ....shared.contracts.review import GuidanceReview
from ...errors import RecordsError
from ...models import Category, CategorySchemaRevision, Record
from ..categories.service import CategoryService
from ..records.model import RecordInput
from ..records.service import RecordService
from ..tags.service import TagService
from .model import (
    CategorySchemaRevisionReceipt,
    RecordCategory,
    RecordCategoryContentSchema,
    RecordCategoryDetail,
    RecordDetail,
    RecordEncoding,
    RecordJsonContent,
    RecordResourceContent,
    RecordSnapshot,
    RecordSummary,
    RecordTag,
    ResourceManifest,
    ResourceManifestPage,
)


@injectable
@dataclass(frozen=True)
class RecordContentService:
    records: RecordService
    categories: CategoryService
    tags: TagService
    review: GuidanceReview

    def record_summary(self, record: Record) -> RecordSummary:
        return RecordSummary(
            id=record.id,
            title=record.title,
            category=RecordCategory(
                id=record.category.id,
                title=record.category.title,
                schema_version=record.category.schema_version,
            ),
            schema_version=record.schema_version,
            tags=tuple(RecordTag(id=tag.id, name=tag.name) for tag in record.tags.all()),
        )

    def record_detail(self, record: Record) -> RecordDetail:
        return self.records.document(record).detail(record.id, record.title, record.revision)

    def read_snapshot(self, snapshot: RecordSnapshot, offset: int, limit: int) -> RecordJsonContent:
        document = self._canonical_json(snapshot.model_dump(mode="json"))
        size = self._effective_limit(len(document), offset, limit)
        end = self._next_offset(document, offset, size)
        return RecordJsonContent(
            record_id=snapshot.detail.id,
            revision=self._revision(document),
            offset=offset,
            limit=size,
            total_characters=len(document),
            content=document[offset:end],
            has_more=end < len(document),
            next_offset=end,
        )

    def schema_proposal(self, id: str, schema: dict[str, JsonValue]) -> tuple[Category, GuidanceChange, GuidanceImpact]:
        self.review.lock()
        category, members = self.categories.publication(id)
        impact = self.review.impact(tuple(key for key, _, _, _ in members))
        return category, self.schema_change(category, members, schema), impact

    def publish_schema(
        self,
        id: str,
        content_schema: dict[str, JsonValue],
        actor: Actor,
    ) -> CategorySchemaRevisionReceipt:
        schema = self.categories.valid_schema(content_schema)
        with transaction.atomic():
            category, change, impact = self.schema_proposal(id, schema)
            if not impact.has_authority():
                return self.category_schema_receipt(self.categories.update_content_schema(category, schema))
            review = self.review.preview(actor, change, impact)
        with transaction.atomic():
            category, current, audience = self.schema_proposal(id, schema)
            self.review.authorize(actor, current, audience, review.receipt)
            revision = self.categories.update_content_schema(category, schema)
            return self.category_schema_receipt(revision)

    def schema_change(
        self, category: Category, members: tuple[tuple[str, str, int, int], ...], schema: dict[str, JsonValue]
    ) -> GuidanceChange:
        base = [category.id, category.title, category.schema_version, category.content_schema]
        differences = unified_diff(
            RecordEncoding().lines(category.content_schema),
            RecordEncoding().lines(schema),
            fromfile="Current schema",
            tofile="Proposed schema",
            lineterm="",
        )
        return GuidanceChange(
            operation=GuidanceOperation.SCHEMA,
            target=category.id,
            payload_digest=self._revision(self._canonical_json([base, members, schema])),
            sources=tuple(
                self.records.guidance_source(key, f"{title} · Saved version {revision} · Schema v{version}")
                for key, title, revision, version in members
            ),
            differences=(
                f"{category.title} · Publish a new schema after v{category.schema_version}",
                "Existing records keep their assigned schema. Mandatory guidance will be stale. "
                "Create replacement records under the new schema, preserving content, tags and resources. "
                "Review, publish and bind the updated contract.",
                *differences,
            ),
        )

    def changes(self, current: RecordSnapshot, proposed: RecordInput, schema_version: int) -> GuidanceChange:
        previous = current.input.model_dump(mode="json")
        desired = proposed.model_dump(mode="json")
        previous["schema_version"] = current.detail.schema_version
        desired["schema_version"] = schema_version
        self.tags.require_all(proposed.tag_ids)
        self.categories.validate_content(proposed.category_id, schema_version, proposed.content)
        payload_digest = self._revision(self._canonical_json([current.detail.revision, desired]))
        previous.pop("category_id")
        desired.pop("category_id")
        previous.pop("tag_ids")
        desired.pop("tag_ids")
        if current.detail.category.id != proposed.category_id:
            previous["removed_category"] = current.detail.category.title
            desired["added_category"] = self.categories.get(proposed.category_id).title
        saved = {tag.id: tag.name for tag in current.detail.tags}
        selected = set(proposed.tag_ids)
        removed, added = saved.keys() - selected, selected - saved.keys()
        if removed:
            previous["removed_tags"] = sorted(saved[key] for key in removed)
        if added:
            desired["added_tags"] = sorted(self.tags.get(key).name for key in added)
        diff = unified_diff(
            RecordEncoding().lines(previous),
            RecordEncoding().lines(desired),
            fromfile="Saved version",
            tofile="Proposed version",
            lineterm="",
        )
        return GuidanceChange(
            operation=GuidanceOperation.UPDATE,
            target=current.detail.id,
            sources=(
                self.records.guidance_source(
                    current.detail.id, f"{current.detail.title} · Saved version {current.detail.revision}"
                ),
            ),
            payload_digest=payload_digest,
            differences=tuple(diff),
        )

    def read_record_content(
        self,
        record_id: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> RecordJsonContent:
        content = self._canonical_json(self.records.get(record_id).content)
        revision = self._revision(content)
        self._require_revision(revision, expected_revision)
        effective_limit = self._effective_limit(len(content), offset, limit)
        next_offset = self._next_offset(content, offset, effective_limit)
        return RecordJsonContent(
            record_id=record_id,
            revision=revision,
            offset=offset,
            limit=effective_limit,
            total_characters=len(content),
            content=content[offset:next_offset],
            has_more=next_offset < len(content),
            next_offset=next_offset,
        )

    def read_record_resource_manifests(
        self,
        record_id: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> ResourceManifestPage:
        manifests = self._resource_manifests(self.records.get(record_id))
        document = self._canonical_json([item.model_dump(mode="json") for item in manifests])
        revision = self._revision(document)
        self._require_revision(revision, expected_revision)
        if offset > len(manifests):
            raise RecordsError("Record resource-manifest offset is outside the collection.")
        effective_limit = self._effective_limit(len(manifests), offset, limit)
        items = manifests[offset : offset + effective_limit]
        next_offset = offset + len(items)
        return ResourceManifestPage(
            record_id=record_id,
            revision=revision,
            offset=offset,
            limit=effective_limit,
            total=len(manifests),
            items=items,
            has_more=next_offset < len(manifests),
            next_offset=next_offset,
        )

    def category_detail(self, category: Category) -> RecordCategoryDetail:
        content = self.canonical_schema(category.id, category.schema_version)
        return RecordCategoryDetail(
            id=category.id,
            title=category.title,
            schema_version=category.schema_version,
            content_schema_revision=self._revision(content),
            content_schema_size_bytes=len(content.encode("utf-8")),
        )

    def category_schema_receipt(self, schema: CategorySchemaRevision) -> CategorySchemaRevisionReceipt:
        content = self.canonical_schema(schema.category_id, schema.version)
        return CategorySchemaRevisionReceipt(
            category_id=schema.category_id,
            version=schema.version,
            revision=self._revision(content),
            size_bytes=len(content.encode("utf-8")),
        )

    def read_record_resource(
        self,
        record_id: str,
        path: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> RecordResourceContent:
        resource = self.records.get_resource(record_id, path)
        revision = self._revision(resource.content)
        self._require_revision(revision, expected_revision)
        effective_limit = self._effective_limit(len(resource.content), offset, limit)
        next_offset = self._next_offset(resource.content, offset, effective_limit)
        return RecordResourceContent(
            record_id=record_id,
            path=resource.path,
            language=resource.language,
            media_type=self.media_type(resource.path),
            revision=revision,
            offset=offset,
            limit=effective_limit,
            total_characters=len(resource.content),
            content=resource.content[offset:next_offset],
            has_more=next_offset < len(resource.content),
            next_offset=next_offset,
        )

    def read_record_category_content_schema(
        self,
        category_id: str,
        schema_version: int,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> RecordCategoryContentSchema:
        schema = self.canonical_schema(category_id, schema_version)
        revision = self._revision(schema)
        self._require_revision(revision, expected_revision)
        effective_limit = self._effective_limit(len(schema), offset, limit)
        next_offset = self._next_offset(schema, offset, effective_limit)
        return RecordCategoryContentSchema(
            category_id=category_id,
            schema_version=schema_version,
            revision=revision,
            offset=offset,
            limit=effective_limit,
            total_characters=len(schema),
            content=schema[offset:next_offset],
            has_more=next_offset < len(schema),
            next_offset=next_offset,
        )

    def resource_revision(self, record_id: str, path: str) -> str:
        return self._revision(self.records.get_resource(record_id, path).content)

    def category_schema_revision(self, category_id: str, schema_version: int) -> str:
        return self._revision(self.canonical_schema(category_id, schema_version))

    def canonical_schema(self, category_id: str, schema_version: int) -> str:
        revision = self.categories.get_revision(category_id, schema_version)
        return self._canonical_json(revision.content_schema)

    def media_type(self, path: str) -> str:
        return RecordEncoding().media_type(path)

    def _revision(self, content: str) -> str:
        return RecordEncoding().revision(content)

    def _canonical_json(self, value: object) -> str:
        return RecordEncoding().canonical(value)

    def _resource_manifests(self, record: Record) -> tuple[ResourceManifest, ...]:
        return self.records.document(record).manifests()

    def _effective_limit(self, total: int, offset: int, limit: int) -> int:
        return max(1, total - offset) if limit == 0 else limit

    def _require_revision(self, revision: str, expected_revision: str) -> None:
        if revision != expected_revision:
            raise RecordsError("Record content changed; get its manifest again before reading content.")

    def _next_offset(self, content: str, offset: int, limit: int) -> int:
        if offset > len(content):
            raise RecordsError("Record content offset is outside the document.")
        return min(offset + limit, len(content))
