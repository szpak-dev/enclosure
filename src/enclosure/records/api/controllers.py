from collections.abc import Callable
from typing import Annotated

from django.http import HttpRequest
from modwire_hex.django import DjangoRequest
from ninja import Path, Query, Status
from ninja_extra import ControllerBase, api_controller, http_get, route
from sirenity import (
    SirenContinuation,
    SirenFollowUp,
    SirenItemFollowUp,
    SirenScope,
    SirenSourceInput,
    siren_follow_ups,
    siren_pagination,
)

from ...shared.contracts.guidance import GuidancePreview
from ...shared.http.authentication import RequestIdentity
from ...shared.http.permissions import ReadSecurityPermission, SecurityPermission
from ..services.facade import Actor, RecordConflict, RecordDetail, RecordInput, RecordOperation, RecordsService
from . import schemas


@api_controller("/records/tags", tags=["Record tags"], permissions=[SecurityPermission])
class TagsController(ControllerBase):
    @route.post(
        "",
        response={201: schemas.Tag},
        operation_id="create_record_tag",
        summary="Create a record tag",
        description="Create a tag for classifying records.",
    )
    def create(self, request, body: schemas.WriteTag):
        tag = DjangoRequest.resolve(request, RecordsService).create_tag(body.name)
        return Status(201, tag)

    @siren_pagination(
        http_get,
        "",
        response=schemas.TagPage,
        operation_id="find_record_tags",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={},
        item_follow_ups={
            "tag": SirenItemFollowUp(
                operation_id="get_record_tag",
                parameters={"path.tag_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List record tags",
        description="Return one bounded page of tags available for classifying records.",
    )
    def find_all(self, request, query: Query[schemas.FindPage]):
        return DjangoRequest.resolve(request, RecordsService).find_tag_page(query.offset, query.limit)

    @route.get(
        "/{tag_id}",
        response=schemas.Tag,
        operation_id="get_record_tag",
        summary="Get a record tag",
        description="Return a tag used to classify records.",
    )
    def get(self, request, tag_id: Annotated[str, Path(description="Record tag identifier.")]):
        return DjangoRequest.resolve(request, RecordsService).get_tag(tag_id)

    @route.put(
        "/{tag_id}",
        response=schemas.Tag,
        operation_id="update_record_tag",
        summary="Update a record tag",
        description="Replace a record tag's name.",
    )
    def update(
        self,
        request,
        tag_id: Annotated[str, Path(description="Record tag identifier.")],
        body: schemas.WriteTag,
    ):
        return DjangoRequest.resolve(request, RecordsService).update_tag(tag_id, body.name)

    @route.delete(
        "/{tag_id}",
        response={204: None},
        operation_id="delete_record_tag",
        summary="Delete a record tag",
        description="Delete an unused record tag.",
    )
    def delete(self, request, tag_id: Annotated[str, Path(description="Record tag identifier.")]):
        DjangoRequest.resolve(request, RecordsService).delete_tag(tag_id)
        return Status(204, None)


@api_controller("/records", tags=["Records"], permissions=[SecurityPermission])
class RecordsController(ControllerBase):
    def record_input(self, body: schemas.WriteRecord) -> RecordInput:
        return RecordInput.model_validate(body, from_attributes=True)

    def guarded[T](
        self,
        request: HttpRequest,
        operation: Callable[[RecordsService, Actor], T],
        status: int,
    ) -> Status[T] | Status[schemas.StaleRecord]:
        records = DjangoRequest.resolve(request, RecordsService)
        actor = DjangoRequest.resolve(request, RequestIdentity).bound_actor(request)
        try:
            return Status(status, operation(records, actor))
        except RecordConflict as error:
            return Status(409, schemas.StaleRecord(detail=str(error)))

    @route.post(
        "",
        response={201: schemas.Record},
        operation_id="create_record",
        summary="Create a record",
        description="Store a categorized, tagged record and its source resources.",
    )
    def create(self, request, body: schemas.WriteRecord):
        record = DjangoRequest.resolve(request, RecordsService).create_record_detail(self.record_input(body))
        return Status(201, record)

    @siren_pagination(
        http_get,
        "",
        response=schemas.RecordPage,
        operation_id="find_records",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={},
        item_follow_ups={
            "record": SirenItemFollowUp(
                operation_id=RecordOperation.READ.value,
                parameters={"path.record_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List records",
        description="Return one bounded page of compact record summaries.",
    )
    def find_all(self, request, query: Query[schemas.FindPage]):
        return DjangoRequest.resolve(request, RecordsService).find_record_page(query.offset, query.limit)

    @route.post(
        "/search-results",
        permissions=[ReadSecurityPermission],
        response=list[schemas.RecordSummary],
        operation_id="search_records",
        summary="Search records",
        description="Find compact record summaries by semantic similarity to a natural-language query.",
    )
    def search(self, request, body: schemas.SearchRecords):
        return DjangoRequest.resolve(request, RecordsService).search_records(body.query, body.limit)

    @route.post(
        "/categories",
        response={201: schemas.Category},
        operation_id="create_record_category",
        summary="Create a record category",
        description="Create a category whose JSON Schema validates record content.",
    )
    def create_category(self, request, body: schemas.CreateCategory):
        category = DjangoRequest.resolve(request, RecordsService).create_category_detail(
            body.title, body.content_schema
        )
        return Status(201, category)

    @siren_pagination(
        http_get,
        "/categories",
        response=schemas.CategoryPage,
        operation_id="find_record_categories",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={},
        item_follow_ups={
            "category": SirenItemFollowUp(
                operation_id="get_record_category",
                parameters={"path.category_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List record categories",
        description="Return one bounded page of compact record category references.",
    )
    def find_all_categories(self, request, query: Query[schemas.FindPage]):
        return DjangoRequest.resolve(request, RecordsService).find_category_page(query.offset, query.limit)

    @siren_follow_ups(
        http_get,
        "/categories/{category_id}",
        response=schemas.Category,
        operation_id="get_record_category",
        follow_ups={
            "content_schema": SirenFollowUp(
                operation_id="read_record_category_content_schema",
                parameters={
                    "path.category_id": "id",
                    "query.schema_version": "schema_version",
                    "query.expected_revision": "content_schema_revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=200,
        summary="Get a record category",
        description="Return a record category and its content schema.",
    )
    def get_category(
        self,
        request,
        category_id: Annotated[str, Path(description="Record category identifier.")],
    ):
        return DjangoRequest.resolve(request, RecordsService).get_category_detail(category_id)

    @route.put(
        "/categories/{category_id}",
        response=schemas.Category,
        operation_id="update_record_category",
        summary="Update a record category",
        description="Replace a record category's title.",
    )
    def update_category(
        self,
        request,
        category_id: Annotated[str, Path(description="Record category identifier.")],
        body: schemas.UpdateCategory,
    ):
        return DjangoRequest.resolve(request, RecordsService).update_category_detail(
            category_id,
            body.title,
        )

    @siren_follow_ups(
        route.put,
        "/categories/{category_id}/content-schema",
        response=schemas.CategorySchemaRevision,
        operation_id="update_record_category_content_schema",
        follow_ups={
            "content_schema": SirenFollowUp(
                operation_id="read_record_category_content_schema",
                parameters={
                    "path.category_id": "category_id",
                    "query.schema_version": "version",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=200,
        summary="Update a record category content schema",
        description=(
            "Publish a schema. For protected guidance, inspect the returned review "
            "and retry the exact request after human approval."
        ),
    )
    def update_category_content_schema(
        self,
        request,
        category_id: Annotated[str, Path(description="Record category identifier.")],
        body: schemas.UpdateCategoryContentSchema,
    ):
        return DjangoRequest.resolve(request, RecordsService).update_category_content_schema_receipt(
            category_id,
            body.content_schema,
            DjangoRequest.resolve(request, RequestIdentity).bound_actor(request),
        )

    @SirenContinuation(
        http_get,
        "/categories/{category_id}/content-schema",
        response=schemas.RecordCategoryContentSchema,
        operation_id="read_record_category_content_schema",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "category_id": SirenSourceInput(location="path", name="category_id"),
            "schema_version": SirenSourceInput(location="query", name="schema_version"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read a record category content schema",
        description="Read one bounded page from a revision-pinned category content schema.",
    )
    def read_category_content_schema(
        self,
        request,
        category_id: Annotated[str, Path(description="Record category identifier.")],
        query: Query[schemas.ReadRecordCategoryContentSchema],
    ):
        return DjangoRequest.resolve(request, RecordsService).read_record_category_content_schema(
            category_id,
            query.schema_version,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @route.delete(
        "/categories/{category_id}",
        response={204: None},
        operation_id="delete_record_category",
        summary="Delete a record category",
        description="Delete an unused record category.",
    )
    def delete_category(
        self,
        request,
        category_id: Annotated[str, Path(description="Record category identifier.")],
    ):
        DjangoRequest.resolve(request, RecordsService).delete_category(category_id)
        return Status(204, None)

    @siren_follow_ups(
        http_get,
        "/{record_id}",
        response=schemas.Record,
        operation_id=RecordOperation.READ.value,
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_record_content",
                parameters={
                    "path.record_id": "id",
                    "query.expected_revision": "content_revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            ),
            "versions": SirenFollowUp(
                operation_id="find_record_versions",
                parameters={"path.record_id": "id"},
                rel="collection",
                scope=SirenScope.COLLECTION,
            ),
            "resource_manifests": SirenFollowUp(
                operation_id="read_record_resource_manifests",
                parameters={
                    "path.record_id": "id",
                    "query.expected_revision": "resources_revision",
                },
                rel="collection",
                scope=SirenScope.COLLECTION,
            ),
        },
        status=200,
        summary="Get a record",
        description="Return a record with its category, tags, content, and source resources.",
    )
    def get(self, request, record_id: Annotated[str, Path(description="Record identifier.")]):
        return DjangoRequest.resolve(request, RecordsService).get_record_detail(record_id)

    @SirenContinuation(
        http_get,
        "/{record_id}/content",
        response=schemas.RecordJsonContent,
        operation_id="read_record_content",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "record_id": SirenSourceInput(location="path", name="record_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read record content",
        description="Read one bounded page from revision-pinned canonical record JSON.",
    )
    def read_content(
        self,
        request,
        record_id: Annotated[str, Path(description="Record identifier.")],
        query: Query[schemas.ReadRecordContent],
    ):
        return DjangoRequest.resolve(request, RecordsService).read_record_content(
            record_id,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @siren_pagination(
        http_get,
        "/{record_id}/resource-manifests",
        response=schemas.ResourceManifestPage,
        operation_id="read_record_resource_manifests",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "record_id": SirenSourceInput(location="path", name="record_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        item_follow_ups={
            "resource": SirenItemFollowUp(
                operation_id="read_record_resource",
                parameters={
                    "query.path": "path",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={
                    "record_id": SirenSourceInput(location="path", name="record_id"),
                },
                item_collection="items",
            )
        },
        status=200,
        summary="Read record resource manifests",
        description="Read one bounded page from a revision-pinned resource-manifest document.",
    )
    def read_resource_manifests(
        self,
        request,
        record_id: Annotated[str, Path(description="Record identifier.")],
        query: Query[schemas.ReadRecordResourceManifests],
    ):
        return DjangoRequest.resolve(request, RecordsService).read_record_resource_manifests(
            record_id,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @SirenContinuation(
        http_get,
        "/{record_id}/resources/content",
        response=schemas.RecordResourceContent,
        operation_id="read_record_resource",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "record_id": SirenSourceInput(location="path", name="record_id"),
            "path": SirenSourceInput(location="query", name="path"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read a record resource",
        description="Read one bounded page from an exact revision-pinned record resource path.",
    )
    def read_resource(
        self,
        request,
        record_id: Annotated[str, Path(description="Record identifier.")],
        query: Query[schemas.ReadRecordResource],
    ):
        return DjangoRequest.resolve(request, RecordsService).read_record_resource(
            record_id,
            query.path,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @siren_pagination(
        http_get,
        "/{record_id}/versions",
        response=schemas.RecordHistoryPage,
        operation_id="find_record_versions",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={"record_id": SirenSourceInput(location="path", name="record_id")},
        item_follow_ups={
            "snapshot": SirenItemFollowUp(
                operation_id="read_record_snapshot",
                parameters={"path.revision": "revision"},
                source_inputs={"record_id": SirenSourceInput(location="path", name="record_id")},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            ),
        },
        status=200,
        summary="List saved versions",
        description="Read a page of the record history, newest first.",
    )
    def history(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        query: Query[schemas.FindPage],
    ) -> schemas.RecordHistoryPage:
        versions = DjangoRequest.resolve(request, RecordsService).record_history(
            record_id, query.offset, query.limit + 1
        )
        items = [schemas.RecordRevision.model_validate(version) for version in versions[: query.limit]]
        return schemas.RecordHistoryPage(
            items=items,
            has_more=len(versions) > query.limit,
            next_offset=query.offset + len(items),
            limit=query.limit,
        )

    @SirenContinuation(
        http_get,
        "/{record_id}/versions/{revision}",
        response=schemas.RecordJsonContent,
        operation_id="read_record_snapshot",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "record_id": SirenSourceInput(location="path", name="record_id"),
            "revision": SirenSourceInput(location="path", name="revision"),
        },
        summary="Read a saved version",
        description="Read a bounded portion of a saved record including the original attachments.",
    )
    def snapshot(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        revision: Annotated[int, Path(ge=1, description="Saved version.")],
        query: Query[schemas.SnapshotWindow],
    ) -> schemas.RecordJsonContent:
        page = DjangoRequest.resolve(request, RecordsService).read_record_snapshot(
            record_id,
            revision,
            query.offset,
            query.limit,
        )
        return schemas.RecordJsonContent.model_validate(page)

    @route.post(
        "/{record_id}/update-preview",
        response={200: GuidancePreview, 409: schemas.StaleRecord},
        operation_id="preview_record_update",
        summary="Review the full replacement and affected projects",
        description="Review the full replacement and affected projects.",
    )
    def preview_record_update(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        body: schemas.ReplaceRecord,
    ) -> Status[GuidancePreview] | Status[schemas.StaleRecord]:
        return self.guarded(
            request,
            lambda records, actor: records.preview_record_update(
                record_id, self.record_input(body), body.expected_revision, actor
            ),
            200,
        )

    @route.put(
        "/{record_id}",
        response={200: schemas.Record, 409: schemas.StaleRecord},
        operation_id="update_record",
        summary="Save a reviewed record against its original version",
        description="Save a reviewed record against its original version.",
    )
    def update_record(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        body: schemas.SaveRecord,
    ) -> Status[RecordDetail] | Status[schemas.StaleRecord]:
        return self.guarded(
            request,
            lambda records, actor: records.update_record_detail(
                record_id, self.record_input(body), body.expected_revision, actor, body.receipt
            ),
            200,
        )

    @route.post(
        "/{record_id}/versions/{revision}/restore-preview",
        response={200: GuidancePreview, 409: schemas.StaleRecord},
        operation_id="preview_record_restore",
        summary="Preview restoring a saved version",
        description="Preview restoring a saved version.",
    )
    def preview_record_restore(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        revision: Annotated[int, Path(ge=1, description="Version to restore.")],
        body: schemas.RecordBase,
    ) -> Status[GuidancePreview] | Status[schemas.StaleRecord]:
        return self.guarded(
            request,
            lambda records, actor: records.preview_record_restore(record_id, revision, body.expected_revision, actor),
            200,
        )

    @route.post(
        "/{record_id}/versions/{revision}/restore",
        response={200: schemas.Record, 409: schemas.StaleRecord},
        operation_id="restore_record",
        summary="Restore a reviewed version as a new save",
        description="Restore a reviewed version as a new save.",
    )
    def restore_record(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        revision: Annotated[int, Path(ge=1, description="Version to restore.")],
        body: schemas.ConfirmRecordChange,
    ) -> Status[RecordDetail] | Status[schemas.StaleRecord]:
        return self.guarded(
            request,
            lambda records, actor: records.restore_record(
                record_id, revision, body.expected_revision, actor, body.receipt
            ),
            200,
        )

    @route.post(
        "/{record_id}/delete-preview",
        response={200: GuidancePreview, 409: schemas.StaleRecord},
        operation_id="preview_record_delete",
        summary="Preview deletion and affected projects",
        description="Preview deletion and affected projects.",
    )
    def preview_record_delete(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        body: schemas.RecordBase,
    ) -> Status[GuidancePreview] | Status[schemas.StaleRecord]:
        return self.guarded(
            request,
            lambda records, actor: records.preview_record_delete(record_id, body.expected_revision, actor),
            200,
        )

    @route.delete(
        "/{record_id}",
        response={204: None, 409: schemas.StaleRecord},
        operation_id="delete_record",
        summary="Permanently delete the reviewed record and history",
        description="Permanently delete the reviewed record and history.",
    )
    def delete_record(
        self,
        request: HttpRequest,
        record_id: Annotated[str, Path(description="Record identifier.")],
        query: Query[schemas.ConfirmRecordChange],
    ) -> Status[None] | Status[schemas.StaleRecord]:
        return self.guarded(
            request,
            lambda records, actor: records.delete_record(record_id, query.expected_revision, actor, query.receipt),
            204,
        )
