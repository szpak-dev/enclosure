from dataclasses import dataclass

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import QuerySet
from pydantic import JsonValue
from wireup import injectable

from ...shared.contracts.actor import Actor
from ...shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidanceOperation, GuidancePreview
from ...shared.contracts.review import GuidanceReview
from ..errors import RecordConflict, RecordsError
from ..models import Category, Record, Tag
from ..operations import RecordOperation
from .categories.service import CategoryService
from .content import (
    CategoryPage,
    CategorySchemaRevisionReceipt,
    RecordCategoryContentSchema,
    RecordCategoryDetail,
    RecordDetail,
    RecordJsonContent,
    RecordPage,
    RecordResourceContent,
    RecordSummary,
    ResourceManifestPage,
    TagPage,
)
from .content.model import RecordRevision, RecordSnapshot
from .content.service import RecordContentService
from .records.model import RecordInput
from .records.service import RecordService
from .tags.service import TagService

__all__ = ["Actor", "RecordConflict", "RecordDetail", "RecordInput", "RecordOperation", "RecordsService"]


@injectable
@dataclass(frozen=True)
class RecordsService:
    categories: CategoryService
    tags: TagService
    records: RecordService
    content: RecordContentService
    review: GuidanceReview

    def create_category(self, title: str, content_schema: dict[str, JsonValue]) -> Category:
        return self.categories.create(title, content_schema)

    def create_category_detail(self, title: str, content_schema: dict[str, JsonValue]) -> RecordCategoryDetail:
        return self.content.category_detail(self.create_category(title, content_schema))

    def get_category(self, id: str) -> Category:
        return self.categories.get(id)

    def get_category_detail(self, id: str) -> RecordCategoryDetail:
        return self.content.category_detail(self.get_category(id))

    def find_all_categories(self, offset: int, limit: int) -> QuerySet[Category]:
        return self.categories.find_all(offset, limit)

    def find_category_page(self, offset: int, limit: int) -> CategoryPage:
        categories = tuple(self.find_all_categories(offset, limit))
        items = categories[:limit]
        return CategoryPage(
            items=items,
            has_more=len(categories) > limit,
            next_offset=offset + len(items),
            limit=limit,
        )

    def update_category(self, id: str, title: str) -> Category:
        return self.categories.update(id, title)

    def update_category_detail(
        self,
        id: str,
        title: str,
    ) -> RecordCategoryDetail:
        return self.content.category_detail(self.update_category(id, title))

    def schema_proposal(self, id: str, schema: dict[str, JsonValue]) -> tuple[Category, GuidanceChange, GuidanceImpact]:
        self.review.lock()
        category, members = self.categories.publication(id)
        impact = self.review.impact(tuple(key for key, _, _, _ in members))
        return category, self.content.schema_change(category, members, schema), impact

    def update_category_content_schema_receipt(
        self,
        id: str,
        content_schema: dict[str, JsonValue],
        actor: Actor,
    ) -> CategorySchemaRevisionReceipt:
        schema = self.categories.valid_schema(content_schema)
        with transaction.atomic():
            category, change, impact = self.schema_proposal(id, schema)
            if not impact.has_authority():
                return self.content.category_schema_receipt(self.categories.update_content_schema(category, schema))
            review = self.review.preview(actor, change, impact)
        with transaction.atomic():
            category, current, audience = self.schema_proposal(id, schema)
            self.review.authorize(actor, current, audience, review.receipt)
            revision = self.categories.update_content_schema(category, schema)
            return self.content.category_schema_receipt(revision)

    def delete_category(self, id: str) -> None:
        self.categories.delete(id)

    def create_tag(self, name: str) -> Tag:
        return self.tags.create(name)

    def get_tag(self, id: str) -> Tag:
        return self.tags.get(id)

    def find_all_tags(self, offset: int, limit: int) -> QuerySet[Tag]:
        return self.tags.find_all(offset, limit)

    def find_tag_page(self, offset: int, limit: int) -> TagPage:
        tags = tuple(self.find_all_tags(offset, limit))
        items = tags[:limit]
        return TagPage(
            items=items,
            has_more=len(tags) > limit,
            next_offset=offset + len(items),
            limit=limit,
        )

    def update_tag(self, id: str, name: str) -> Tag:
        return self.tags.update(id, name)

    def delete_tag(self, id: str) -> None:
        self.tags.delete(id)

    @transaction.atomic
    def create_record(self, data: RecordInput) -> Record:
        schema_version = self.categories.current_schema_version(data.category_id)
        self.categories.validate_content(data.category_id, schema_version, data.content)
        self.tags.require_all(data.tag_ids)
        return self.records.create(data, schema_version)

    def create_record_detail(self, data: RecordInput) -> RecordDetail:
        return self.content.record_detail(self.create_record(data))

    def get_record(self, id: str) -> Record:
        return self.records.get(id)

    def get_record_detail(self, id: str) -> RecordDetail:
        return self.content.record_detail(self.get_record(id))

    def find_all_records(self, offset: int, limit: int) -> QuerySet[Record]:
        return self.records.find_all(offset, limit)

    def find_record_page(self, offset: int, limit: int) -> RecordPage:
        records = tuple(self.find_all_records(offset, limit))
        items = tuple(self.content.record_summary(record) for record in records[:limit])
        return RecordPage(
            items=items,
            has_more=len(records) > limit,
            next_offset=offset + len(items),
            limit=limit,
        )

    def search_records(
        self,
        query: str,
        limit: int = 10,
        record_ids: tuple[str, ...] | None = None,
    ) -> list[RecordSummary]:
        return [self.content.record_summary(record) for record in self.records.search(query, limit, record_ids)]

    def record_history(self, id: str, offset: int, limit: int) -> tuple[RecordRevision, ...]:
        return self.records.history(id, offset, limit)

    def read_record_snapshot(self, id: str, revision: int, offset: int, limit: int) -> RecordJsonContent:
        return self.content.read_snapshot(self.records.snapshot(id, revision), offset, limit)

    def replacement(self, id: str, proposed: RecordInput, expected_revision: int) -> tuple[int, GuidanceChange]:
        current = self.records.snapshot(id, expected_revision)
        version = self.records.schema_version(
            current, proposed.category_id, self.categories.current_schema_version(proposed.category_id)
        )
        return version, self.content.changes(current, proposed, version)

    def restoration(self, id: str, revision: int, expected_revision: int) -> tuple[RecordSnapshot, GuidanceChange]:
        current = self.records.snapshot(id, expected_revision)
        source = self.records.snapshot(id, revision)
        try:
            self.categories.current_schema_version(source.detail.category.id)
            change = self.content.changes(current, source.input, source.detail.schema_version)
        except ObjectDoesNotExist as error:
            raise RecordsError(
                "A saved category, schema or tag is unavailable. You can still inspect the saved version."
            ) from error
        return source, change.model_copy(
            update={
                "operation": GuidanceOperation.RESTORE,
                "differences": (f"Restore saved version {revision}", *change.differences),
            }
        )

    def deletion(self, id: str, expected_revision: int) -> GuidanceChange:
        current = self.records.snapshot(id, expected_revision)
        return GuidanceChange(
            operation=GuidanceOperation.DELETE,
            target=id,
            sources=(self.records.guidance_source(id, current.detail.title),),
            payload_digest=str(expected_revision),
            differences=(f"Delete {current.detail.title} and its entire version history.",),
        )

    def record_impact(self, id: str) -> GuidanceImpact:
        self.review.lock()
        return self.review.impact((id,))

    @transaction.atomic
    def preview_record_update(
        self,
        id: str,
        proposed: RecordInput,
        expected_revision: int,
        actor: Actor,
    ) -> GuidancePreview:
        impact = self.record_impact(id)
        self.records.lock_revision(id, expected_revision)
        _, change = self.replacement(id, proposed, expected_revision)
        return self.review.preview(actor, change, impact)

    @transaction.atomic
    def update_record_detail(
        self,
        id: str,
        proposed: RecordInput,
        expected_revision: int,
        actor: Actor,
        receipt: str,
    ) -> RecordDetail:
        impact = self.record_impact(id)
        version, change = self.replacement(id, proposed, expected_revision)
        self.review.authorize(actor, change, impact, receipt)
        return self.content.record_detail(self.records.update(id, proposed, version, expected_revision))

    @transaction.atomic
    def preview_record_restore(
        self,
        id: str,
        revision: int,
        expected_revision: int,
        actor: Actor,
    ) -> GuidancePreview:
        impact = self.record_impact(id)
        self.records.lock_revision(id, expected_revision)
        _, change = self.restoration(id, revision, expected_revision)
        return self.review.preview(actor, change, impact)

    @transaction.atomic
    def restore_record(
        self,
        id: str,
        revision: int,
        expected_revision: int,
        actor: Actor,
        receipt: str,
    ) -> RecordDetail:
        impact = self.record_impact(id)
        source, change = self.restoration(id, revision, expected_revision)
        self.review.authorize(actor, change, impact, receipt)
        return self.content.record_detail(self.records.restore(id, source, expected_revision))

    @transaction.atomic
    def preview_record_delete(
        self,
        id: str,
        expected_revision: int,
        actor: Actor,
    ) -> GuidancePreview:
        impact = self.record_impact(id)
        self.records.lock_revision(id, expected_revision)
        return self.review.preview(actor, self.deletion(id, expected_revision), impact)

    @transaction.atomic
    def delete_record(
        self,
        id: str,
        expected_revision: int,
        actor: Actor,
        receipt: str,
    ) -> None:
        impact = self.record_impact(id)
        self.review.authorize(actor, self.deletion(id, expected_revision), impact, receipt)
        self.records.delete(id, expected_revision)

    def read_record_resource(
        self,
        record_id: str,
        path: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> RecordResourceContent:
        return self.content.read_record_resource(record_id, path, expected_revision, offset, limit)

    def read_record_content(
        self,
        record_id: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> RecordJsonContent:
        return self.content.read_record_content(record_id, expected_revision, offset, limit)

    def read_record_resource_manifests(
        self,
        record_id: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> ResourceManifestPage:
        return self.content.read_record_resource_manifests(record_id, expected_revision, offset, limit)

    def read_record_category_content_schema(
        self,
        category_id: str,
        schema_version: int,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> RecordCategoryContentSchema:
        return self.content.read_record_category_content_schema(
            category_id,
            schema_version,
            expected_revision,
            offset,
            limit,
        )
