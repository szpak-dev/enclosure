import hashlib
import json
import mimetypes
from datetime import datetime
from functools import cached_property

from pydantic import BaseModel, ConfigDict, JsonValue

from ...models import Category, Tag
from ..records.model import RecordInput, RecordResourceInput


class RecordContentPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    revision: str
    offset: int
    limit: int
    total_characters: int
    content: str
    has_more: bool
    next_offset: int


class RecordResourceContent(RecordContentPage):
    record_id: str
    path: str
    language: str
    media_type: str


class RecordJsonContent(RecordContentPage):
    record_id: str


class RecordCategoryContentSchema(RecordContentPage):
    category_id: str
    schema_version: int


class ResourceManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    language: str
    media_type: str
    size_bytes: int
    revision: str


class ResourceManifestPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    record_id: str
    revision: str
    offset: int
    limit: int
    total: int
    items: tuple[ResourceManifest, ...]
    has_more: bool
    next_offset: int


class RecordCategory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    schema_version: int


class RecordTag(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    name: str


class RecordSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    category: RecordCategory
    schema_version: int
    tags: tuple[RecordTag, ...]


class RecordDetail(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    category: RecordCategory
    schema_version: int
    tags: tuple[RecordTag, ...]
    content: dict[str, JsonValue]
    content_revision: str
    content_total_characters: int
    resources: tuple[ResourceManifest, ...]
    resources_revision: str
    resource_count: int
    revision: int


class RecordDocument(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    category: RecordCategory
    schema_version: int
    tags: tuple[RecordTag, ...]
    content: dict[str, JsonValue]
    resources: tuple[RecordResourceInput, ...]

    def manifests(self) -> tuple[ResourceManifest, ...]:
        return tuple(
            ResourceManifest(
                path=resource.path,
                language=resource.language,
                media_type=mimetypes.guess_type(resource.path, strict=False)[0] or "text/plain",
                size_bytes=len(resource.content.encode()),
                revision=hashlib.sha256(resource.content.encode()).hexdigest(),
            )
            for resource in self.resources
        )

    def detail(self, record_id: str, title: str, revision: int) -> RecordDetail:
        content = json.dumps(self.content, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        manifests = self.manifests()
        manifest = json.dumps(
            [item.model_dump(mode="json") for item in manifests],
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        return RecordDetail(
            id=record_id,
            title=title,
            revision=revision,
            category=self.category,
            schema_version=self.schema_version,
            tags=self.tags,
            content=self.content,
            content_revision=hashlib.sha256(content.encode()).hexdigest(),
            content_total_characters=len(content),
            resources=manifests,
            resource_count=len(manifests),
            resources_revision=hashlib.sha256(manifest.encode()).hexdigest(),
        )


class RecordRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, from_attributes=True)

    revision: int
    title: str
    saved_at: datetime


class RecordSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    detail: RecordDetail
    resources: tuple[RecordResourceInput, ...]

    @cached_property
    def input(self) -> RecordInput:
        return RecordInput(
            title=self.detail.title,
            content=self.detail.content,
            category_id=self.detail.category.id,
            tag_ids=tuple(tag.id for tag in self.detail.tags),
            resources=self.resources,
        )


class RecordCategoryDetail(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    schema_version: int
    content_schema_revision: str
    content_schema_size_bytes: int


class CategorySchemaRevisionReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    category_id: str
    version: int
    revision: str
    size_bytes: int


class TagPage(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid", frozen=True)

    items: tuple[Tag, ...]
    has_more: bool
    next_offset: int
    limit: int


class CategoryPage(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid", frozen=True)

    items: tuple[Category, ...]
    has_more: bool
    next_offset: int
    limit: int


class RecordPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    items: tuple[RecordSummary, ...]
    has_more: bool
    next_offset: int
    limit: int
