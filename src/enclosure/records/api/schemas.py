import json
import math
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Self

from django.http import HttpRequest
from pydantic import Field, JsonValue, ValidationInfo, model_validator

from ...shared.schemas import StrictSchema


class RecordJsonBody(StrictSchema):
    @model_validator(mode="after")
    def validate_source(self, info: ValidationInfo) -> Self:
        if info.context is not None:
            request: HttpRequest = info.context["request"]
            json.loads(
                request.body,
                object_pairs_hook=self.unique_fields,
                parse_int=self.exact_integer,
                parse_float=self.exact_number,
                parse_constant=self.exact_number,
            )
        return self

    def unique_fields(self, fields: list[tuple[str, JsonValue]]) -> dict[str, JsonValue]:
        result = dict(fields)
        if len(result) != len(fields):
            raise ValueError("Duplicate JSON key.")
        return result

    def exact_integer(self, token: str) -> int:
        if token == "-0":
            raise ValueError("Negative zero cannot be stored exactly.")
        return int(token)

    def exact_number(self, token: str) -> float:
        value = float(token)
        try:
            if (
                math.isfinite(value)
                and Decimal(token) == Decimal(str(value))
                and not (value == 0 and token.startswith("-"))
            ):
                return value
        except ArithmeticError as error:
            raise ValueError("Invalid JSON number.") from error
        raise ValueError("A JSON number cannot be stored exactly.")


class CreateCategory(RecordJsonBody):
    title: str = Field(description="Unique category title.")
    content_schema: dict[str, JsonValue] = Field(
        description="JSON Schema Draft 2020-12 used to validate record content."
    )


class UpdateCategory(StrictSchema):
    title: str = Field(description="Unique category title.")


class UpdateCategoryContentSchema(RecordJsonBody):
    content_schema: dict[str, JsonValue] = Field(
        description="JSON Schema Draft 2020-12 used to validate record content."
    )


class CategorySchemaRevision(StrictSchema):
    category_id: Annotated[str, Field(description="Record category identifier.")]
    version: int = Field(description="Category-local content schema version.", ge=1)
    revision: str = Field(description="SHA-256 revision of the canonical JSON Schema document.")
    size_bytes: int = Field(description="Canonical JSON Schema size in bytes.", ge=0)


class Category(StrictSchema):
    id: Annotated[str, Field(description="Record category identifier.")]
    title: str = Field(description="Unique category title.")
    schema_version: int = Field(description="Current content schema version.", ge=1)
    content_schema_revision: str = Field(description="SHA-256 revision of the current canonical schema.")
    content_schema_size_bytes: int = Field(description="Current canonical schema size in bytes.", ge=0)


class CategoryReference(StrictSchema):
    id: Annotated[str, Field(description="Record category identifier.")]
    title: str = Field(description="Unique category title.")
    schema_version: int = Field(description="Current content schema version.", ge=1)


class RecordCategory(StrictSchema):
    id: Annotated[str, Field(description="Record category identifier.")]
    title: str = Field(description="Unique category title.")
    schema_version: int = Field(description="Current content schema version.", ge=1)


class WriteTag(StrictSchema):
    name: str = Field(description="Unique tag name.")


class Tag(StrictSchema):
    id: Annotated[str, Field(description="Record tag identifier.")]
    name: str = Field(description="Unique tag name.")


class Resource(StrictSchema):
    path: str = Field(description="Relative path identifying the source resource.")
    language: str = Field(description="Language identifier used to interpret the source resource.")
    content: str = Field(description="Complete source text of the resource.")


class ResourceManifest(StrictSchema):
    path: str = Field(description="Relative path identifying the source resource.")
    language: str = Field(description="Language identifier used to interpret the source resource.")
    media_type: str = Field(description="Media type inferred from the resource path.")
    size_bytes: int = Field(description="Source-resource size in bytes.", ge=0)
    revision: str = Field(description="SHA-256 revision of the complete source text.")


class WriteRecord(RecordJsonBody):
    title: str = Field(description="Human-readable record title.")
    content: dict[str, JsonValue] = Field(description="Content validated against the selected category's schema.")
    category_id: Annotated[str, Field(description="Record category identifier.")] = Field(
        description="Identifier of the category whose schema validates the content."
    )
    tag_ids: list[Annotated[str, Field(description="Record tag identifier.")]] = Field(
        description="Identifiers of tags assigned to the record.", min_length=1
    )
    resources: list[Resource] = Field(
        default_factory=list,
        description="Source resources attached to the record.",
    )

    @model_validator(mode="after")
    def require_unique_assignments(self) -> Self:
        if len(self.tag_ids) != len(set(self.tag_ids)):
            raise ValueError("A record cannot contain the same tag more than once.")
        resource_paths = tuple(resource.path for resource in self.resources)
        if len(resource_paths) != len(set(resource_paths)):
            raise ValueError("A record cannot contain multiple resources with the same path.")
        return self


class RecordFailure(StrEnum):
    STALE = "record_revision_stale"


class StaleRecord(StrictSchema):
    detail: str = Field(description="How to compare the edited record with the latest version.")
    reason_code: RecordFailure = Field(
        default=RecordFailure.STALE, description="The submitted revision is no longer current."
    )


class SnapshotWindow(StrictSchema):
    offset: int = Field(default=0, ge=0, description="Character offset within the saved version.")
    limit: int = Field(default=4096, ge=1, le=10000, description="Maximum characters to return.")


class ReplaceRecord(WriteRecord):
    expected_revision: int = Field(ge=1, description="Complete version opened for editing.")
    resources: list[Resource] = Field(description="Complete attachment set, including all unchanged files.")


class SaveRecord(ReplaceRecord):
    receipt: str = Field(min_length=1, description="Receipt for the exact previewed replacement.")


class RecordRevision(StrictSchema):
    revision: int = Field(ge=1, description="Immutable version number.")
    title: str = Field(description="Record title at the time of this save.")
    saved_at: datetime = Field(description="Time the version was captured.")


class RecordHistoryPage(StrictSchema):
    items: list[RecordRevision] = Field(description="Saved versions in newest-first order.")
    has_more: bool = Field(description="Whether older versions are available.")
    next_offset: int = Field(ge=0, description="Offset for older saves.")
    limit: int = Field(ge=1, description="Maximum versions in this page.")


class RecordBase(StrictSchema):
    expected_revision: int = Field(ge=1, description="Current record version.")


class ConfirmRecordChange(RecordBase):
    receipt: str = Field(min_length=1, description="Receipt for the exact previewed operation.")


class RecordSummary(StrictSchema):
    id: Annotated[str, Field(description="Record identifier.")]
    title: str = Field(description="Human-readable record title.")
    category: RecordCategory = Field(description="Category that defines the record's content schema.")
    schema_version: int = Field(description="Content schema version assigned to the record.", ge=1)
    tags: list[Tag] = Field(description="Tags assigned to the record.")


class Record(RecordSummary):
    revision: int = Field(ge=1, description="Complete record version required for the next edit.")
    content: dict[str, JsonValue] = Field(description="Content validated against the category's schema.")
    content_revision: str = Field(description="SHA-256 revision of the canonical record JSON document.")
    content_total_characters: int = Field(description="Canonical record JSON size in characters.", ge=0)
    resources: list[ResourceManifest] = Field(description="Source-resource manifests without complete bodies.")
    resources_revision: str = Field(description="SHA-256 revision of the canonical resource-manifest document.")
    resource_count: int = Field(description="Number of source-resource manifests.", ge=0)


class FindPage(StrictSchema):
    offset: int = Field(default=0, description="Item offset at which the page starts.", ge=0)
    limit: int = Field(default=50, description="Maximum items returned by the page.", ge=1, le=100)


class TagPage(StrictSchema):
    items: list[Tag] = Field(description="Record tags in this bounded page.")
    has_more: bool = Field(description="Whether another page of record tags remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class CategoryPage(StrictSchema):
    items: list[CategoryReference] = Field(description="Record category references in this bounded page.")
    has_more: bool = Field(description="Whether another page of record categories remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class RecordPage(StrictSchema):
    items: list[RecordSummary] = Field(description="Compact record summaries in this bounded page.")
    has_more: bool = Field(description="Whether another page of records remains.")
    next_offset: int = Field(description="Item offset for the next page.", ge=0)
    limit: int = Field(description="Maximum items requested for this page.", ge=1, le=100)


class ReadRecordContent(StrictSchema):
    expected_revision: str = Field(
        description="SHA-256 revision on which the read is based.",
        pattern=r"^[0-9a-f]{64}$",
    )
    offset: int = Field(default=0, description="Character offset at which the bounded read starts.", ge=0)
    limit: int = Field(default=0, description="Maximum characters returned; zero selects the remainder.", ge=0)


class ReadRecordResourceManifests(StrictSchema):
    expected_revision: str = Field(
        description="SHA-256 manifest revision on which the read is based.",
        pattern=r"^[0-9a-f]{64}$",
    )
    offset: int = Field(default=0, description="Manifest offset at which the page starts.", ge=0)
    limit: int = Field(default=0, description="Maximum manifests returned; zero selects the remainder.", ge=0)


class ReadRecordResource(ReadRecordContent):
    path: str = Field(description="Exact relative path of the source resource.", min_length=1)


class ReadRecordCategoryContentSchema(ReadRecordContent):
    schema_version: int = Field(description="Category-local schema version to read.", ge=1)


class RecordResourceContent(StrictSchema):
    record_id: Annotated[str, Field(description="Record identifier.")]
    path: str = Field(description="Exact relative path of the source resource.")
    language: str = Field(description="Language identifier used to interpret the source resource.")
    media_type: str = Field(description="Media type inferred from the resource path.")
    revision: str = Field(description="SHA-256 revision of the complete source text.")
    offset: int = Field(description="Character offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum characters requested for this page.", ge=1)
    total_characters: int = Field(description="Total characters in the source resource.", ge=0)
    content: str = Field(description="Bounded source-resource content.")
    has_more: bool = Field(description="Whether another bounded page remains.")
    next_offset: int = Field(description="Character offset for the next read.", ge=0)


class RecordJsonContent(StrictSchema):
    record_id: Annotated[str, Field(description="Record identifier.")]
    revision: str = Field(description="SHA-256 revision of the canonical record JSON document.")
    offset: int = Field(description="Character offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum characters selected for this page.", ge=1)
    total_characters: int = Field(description="Total characters in the canonical record JSON document.", ge=0)
    content: str = Field(description="Bounded canonical record JSON content.")
    has_more: bool = Field(description="Whether another bounded page remains.")
    next_offset: int = Field(description="Character offset for the next read.", ge=0)


class ResourceManifestPage(StrictSchema):
    record_id: Annotated[str, Field(description="Record identifier.")]
    revision: str = Field(description="SHA-256 revision of the canonical resource-manifest document.")
    offset: int = Field(description="Manifest offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum manifests selected for this page.", ge=1)
    total: int = Field(description="Total resource manifests.", ge=0)
    items: list[ResourceManifest] = Field(description="Resource manifests in this bounded page.")
    has_more: bool = Field(description="Whether another resource-manifest page remains.")
    next_offset: int = Field(description="Manifest offset for the next read.", ge=0)


class RecordCategoryContentSchema(StrictSchema):
    category_id: Annotated[str, Field(description="Record category identifier.")]
    schema_version: int = Field(description="Category-local schema version used for this read.", ge=1)
    revision: str = Field(description="SHA-256 revision of the canonical JSON Schema document.")
    offset: int = Field(description="Character offset at which this page starts.", ge=0)
    limit: int = Field(description="Maximum characters requested for this page.", ge=1)
    total_characters: int = Field(description="Total characters in the canonical JSON Schema document.", ge=0)
    content: str = Field(description="Bounded canonical JSON Schema content.")
    has_more: bool = Field(description="Whether another bounded page remains.")
    next_offset: int = Field(description="Character offset for the next read.", ge=0)


class SearchRecords(StrictSchema):
    query: str = Field(
        description="Natural-language query used for semantic similarity search.",
        min_length=1,
        pattern=r"\S",
    )
    limit: int = Field(default=10, description="Maximum number of records to return.", ge=1, le=100)
