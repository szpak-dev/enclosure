from typing import Annotated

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

from ...shared.http.permissions import ReadSecurityPermission, SecurityPermission
from ..services.facade import ScaffoldingCandidate, ScaffoldingService
from . import schemas


@api_controller("/scaffoldings", tags=["Scaffoldings"], permissions=[SecurityPermission])
class ScaffoldingController(ControllerBase):
    @route.post(
        "",
        response={201: schemas.Scaffolding},
        operation_id="create_scaffolding",
        summary="Create a scaffolding",
        description="Store a reusable source-code template and its parameter specification.",
    )
    def create(self, request, body: schemas.ScaffoldingInput):
        value = DjangoRequest.resolve(request, ScaffoldingService).create(
            ScaffoldingCandidate.model_validate(body, from_attributes=True)
        )
        return Status(201, value)

    @siren_pagination(
        http_get,
        "",
        response=schemas.ScaffoldingPage,
        operation_id="find_scaffoldings",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={},
        item_follow_ups={
            "scaffolding": SirenItemFollowUp(
                operation_id="get_scaffolding",
                parameters={"path.scaffolding_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List scaffoldings",
        description="Return one bounded page of compact scaffolding references.",
    )
    def find_all(self, request, query: Query[schemas.FindPage]):
        return DjangoRequest.resolve(request, ScaffoldingService).find_page(query.offset, query.limit)

    @route.post(
        "/name-search-results",
        permissions=[ReadSecurityPermission],
        response=list[schemas.ScaffoldingSummary],
        operation_id="search_scaffoldings",
        summary="Search scaffoldings",
        description="Find a bounded set of compact scaffolding references by name and language.",
    )
    def search(self, request, body: schemas.SearchScaffoldings):
        return list(DjangoRequest.resolve(request, ScaffoldingService).search(body.name, body.language_id, body.limit))

    @siren_follow_ups(
        http_get,
        "/{scaffolding_id}",
        response=schemas.Scaffolding,
        operation_id="get_scaffolding",
        follow_ups={
            "template_manifests": SirenFollowUp(
                operation_id="read_scaffolding_template_manifests",
                parameters={
                    "path.scaffolding_id": "id",
                    "query.expected_revision": "templates_revision",
                },
                rel="collection",
                scope=SirenScope.COLLECTION,
            )
        },
        status=200,
        summary="Get a scaffolding",
        description="Return variables and revisioned template manifests without template bodies.",
    )
    def get(self, request, scaffolding_id: Annotated[str, Path(description="Scaffolding identifier.")]):
        return DjangoRequest.resolve(request, ScaffoldingService).get_detail(scaffolding_id)

    @siren_pagination(
        http_get,
        "/{scaffolding_id}/template-manifests",
        response=schemas.TemplateManifestPage,
        operation_id="read_scaffolding_template_manifests",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "scaffolding_id": SirenSourceInput(location="path", name="scaffolding_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        item_follow_ups={
            "template": SirenItemFollowUp(
                operation_id="read_scaffolding_template",
                parameters={
                    "query.path": "path",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={
                    "scaffolding_id": SirenSourceInput(location="path", name="scaffolding_id"),
                },
                item_collection="items",
            )
        },
        status=200,
        summary="Read scaffolding template manifests",
        description="Read one bounded page from a revision-pinned template-manifest document.",
    )
    def read_template_manifests(
        self,
        request,
        scaffolding_id: Annotated[str, Path(description="Scaffolding identifier.")],
        query: Query[schemas.ReadTemplateManifests],
    ):
        return DjangoRequest.resolve(request, ScaffoldingService).read_template_manifests(
            scaffolding_id,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @SirenContinuation(
        http_get,
        "/{scaffolding_id}/template-content",
        response=schemas.ScaffoldingTemplateContent,
        operation_id="read_scaffolding_template",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "scaffolding_id": SirenSourceInput(location="path", name="scaffolding_id"),
            "path": SirenSourceInput(location="query", name="path"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read scaffolding template content",
        description="Read one bounded page from an exact revision-pinned template path.",
    )
    def read_template(
        self,
        request,
        scaffolding_id: Annotated[str, Path(description="Scaffolding identifier.")],
        query: Query[schemas.ReadScaffoldingTemplate],
    ):
        return DjangoRequest.resolve(request, ScaffoldingService).read_template(
            scaffolding_id,
            query.path,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @route.put(
        "/{scaffolding_id}",
        response=schemas.Scaffolding,
        operation_id="update_scaffolding",
        summary="Update a scaffolding",
        description="Replace a scaffolding's metadata and specification.",
    )
    def update(
        self,
        request,
        scaffolding_id: Annotated[str, Path(description="Scaffolding identifier.")],
        body: schemas.ScaffoldingInput,
    ):
        return DjangoRequest.resolve(request, ScaffoldingService).update(
            scaffolding_id, ScaffoldingCandidate.model_validate(body, from_attributes=True)
        )

    @route.post(
        "/{scaffolding_id}/renderings",
        permissions=[ReadSecurityPermission],
        response=schemas.RenderingPage,
        operation_id="render_scaffolding",
        summary="Render a scaffolding",
        description="Return one bounded page of rendered-file manifests and previews.",
    )
    def create_rendering(
        self,
        request,
        scaffolding_id: Annotated[str, Path(description="Scaffolding identifier.")],
        body: schemas.RenderScaffolding,
    ):
        return DjangoRequest.resolve(request, ScaffoldingService).render_page(
            scaffolding_id, body.parameters, body.offset, body.limit
        )

    @route.post(
        "/{scaffolding_id}/rendered-file-content",
        permissions=[ReadSecurityPermission],
        response=schemas.RenderedFileContent,
        operation_id="read_scaffolding_rendered_file",
        summary="Read rendered scaffolding content",
        description="Rerender and read one bounded page from a revision-pinned output path.",
    )
    def read_rendered_file(
        self,
        request,
        scaffolding_id: Annotated[str, Path(description="Scaffolding identifier.")],
        body: schemas.ReadScaffoldingRenderedFile,
    ):
        return DjangoRequest.resolve(request, ScaffoldingService).read_rendered_file(
            scaffolding_id, body.parameters, body.path, body.expected_revision, body.offset, body.limit
        )

    @route.delete(
        "/{scaffolding_id}",
        response={204: None},
        operation_id="delete_scaffolding",
        summary="Delete a scaffolding",
        description="Permanently delete a scaffolding.",
    )
    def delete(self, request, scaffolding_id: Annotated[str, Path(description="Scaffolding identifier.")]):
        DjangoRequest.resolve(request, ScaffoldingService).delete(scaffolding_id)
        return Status(204, None)
