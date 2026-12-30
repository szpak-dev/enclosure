from base64 import b64decode
from typing import Annotated

from django.http import HttpRequest, HttpResponse
from django.utils.cache import patch_vary_headers
from django.utils.http import content_disposition_header
from modwire_hex.django import DjangoRequest
from ninja import Path, Query, Status
from ninja_extra import ControllerBase, api_controller, http_get, http_post, http_put, route
from sirenity import (
    SirenContinuation,
    SirenFollowUp,
    SirenItemFollowUp,
    SirenScope,
    SirenSourceInput,
    siren_follow_ups,
    siren_pagination,
)

from ...shared.contracts.authoring import (
    AuthoringContentPage,
    BindAuthoringModel,
    DiagramAuthoringContext,
    PublishUniversalModel,
)
from ...shared.contracts.universal import UniversalContractModel
from ...shared.http.permissions import SecurityPermission
from ..services.facade import (
    DiagramCommand,
    DiagramOrderField,
    DiagramOrdering,
    DiagramPng,
    DiagramsService,
    SortDirection,
)
from . import schemas


@api_controller("/diagrams/kinds", tags=["Diagram kinds"], permissions=[SecurityPermission])
class DiagramKindsController(ControllerBase):
    @route.get(
        "",
        response=list[schemas.DiagramKind],
        operation_id="find_diagram_kinds",
        summary="List diagram kinds",
        description="Return the Mermaiden diagram kinds available to agents.",
    )
    def find_all(self, request):
        return DjangoRequest.resolve(request, DiagramsService).find_kinds()

    @siren_follow_ups(
        http_get,
        "/{kind}",
        response=schemas.DiagramKindDescription,
        operation_id="get_diagram_kind",
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_diagram_kind_content",
                parameters={
                    "path.kind": "id",
                    "query.expected_revision": "content_revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=200,
        summary="Get a diagram kind",
        description="Return the objects, placements, and commands available for a diagram kind.",
    )
    def get(self, request, kind: Annotated[str, Path(description="Mermaiden diagram-kind identifier.")]):
        return DjangoRequest.resolve(request, DiagramsService).describe_kind(kind)

    @SirenContinuation(
        http_get,
        "/{kind}/content",
        response=schemas.DiagramKindContent,
        operation_id="read_diagram_kind_content",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "kind": SirenSourceInput(location="path", name="kind"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read diagram-kind content",
        description="Read one bounded page from a revision-pinned diagram-kind contract.",
    )
    def read_kind_content(
        self,
        request,
        kind: Annotated[str, Path(description="Mermaiden diagram-kind identifier.")],
        query: Query[schemas.ReadDiagramKindContent],
    ):
        return DjangoRequest.resolve(request, DiagramsService).read_kind_content(
            kind,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @siren_follow_ups(
        http_get,
        "/{kind}/commands/{operation}",
        response=schemas.DiagramCommandSchema,
        operation_id="get_diagram_command_schema",
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_diagram_kind_content",
                parameters={
                    "path.kind": "kind",
                    "query.expected_revision": "content_revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=200,
        summary="Get a diagram command schema",
        description="Return the JSON Schema for one diagram command's arguments.",
    )
    def get_command_schema(
        self,
        request,
        kind: Annotated[str, Path(description="Mermaiden diagram-kind identifier.")],
        operation: Annotated[str, Path(description="Diagram command operation name.")],
    ):
        service = DjangoRequest.resolve(request, DiagramsService)
        description = service.describe_kind(kind)
        return {
            "kind": kind,
            "operation": operation,
            "content_revision": description["content_revision"],
            "content_total_characters": description["content_total_characters"],
            "arguments_schema": service.get_command_schema(kind, operation),
        }


@api_controller("/diagrams/universal-models", tags=["Universal models"], permissions=[SecurityPermission])
class UniversalModelsController(ControllerBase):
    @siren_follow_ups(
        http_post,
        "",
        response=UniversalContractModel,
        operation_id="publish_universal_model",
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_universal_model_content",
                parameters={"path.revision": "revision"},
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=201,
        summary="Publish a universal type model",
        description="Publish the complete language-neutral type registry as an immutable model revision.",
    )
    def publish(self, request: HttpRequest, body: PublishUniversalModel) -> Status[UniversalContractModel]:
        return Status(201, DjangoRequest.resolve(request, DiagramsService).publish_universal_model(body))

    @SirenContinuation(
        http_get,
        "/{revision}",
        response=AuthoringContentPage,
        operation_id="read_universal_model_content",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={"revision": SirenSourceInput(location="path", name="revision")},
        summary="Read universal model content",
        description="Read one bounded page of an immutable universal model's canonical JSON.",
    )
    def read_universal_model_content(
        self,
        request: HttpRequest,
        revision: Annotated[str, Path(description="Immutable universal model revision.")],
        query: Query[schemas.ReadAuthoringContent],
    ) -> AuthoringContentPage:
        return DjangoRequest.resolve(request, DiagramsService).read_universal_model_content(
            revision, query.offset, query.limit
        )


class DiagramCollectionController(ControllerBase):
    def ordering(self, query: schemas.FindDiagramPage) -> DiagramOrdering:
        return DiagramOrdering(field=DiagramOrderField(query.order_by), direction=SortDirection(query.direction))

    def commands(self, commands: list[schemas.DiagramCommand]) -> tuple[DiagramCommand, ...]:
        return tuple(DiagramCommand(operation=item.operation, arguments=item.arguments) for item in commands)


@api_controller("/diagram-sets", tags=["Diagram sets"], permissions=[SecurityPermission])
class DiagramSetsController(DiagramCollectionController):
    @siren_follow_ups(
        http_post,
        "/{diagram_set_id}/authoring-model",
        response=DiagramAuthoringContext,
        operation_id="initialize_authoring_model",
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_authoring_context_content",
                parameters={"query.expected_revision": "revision"},
                source_inputs={"path.diagram_set_id": SirenSourceInput(location="path", name="diagram_set_id")},
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=201,
        summary="Initialize a diagram set's authoring model",
        description="Pin a published universal model and explicit class bindings for a previously unbound set.",
    )
    def initialize_authoring_model(
        self,
        request: HttpRequest,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        body: schemas.InitializeAuthoringModel,
    ) -> Status[DiagramAuthoringContext]:
        context = DjangoRequest.resolve(request, DiagramsService).initialize_authoring_model(
            diagram_set_id, body.model_revision, body.bindings
        )
        return Status(201, context)

    @siren_follow_ups(
        http_put,
        "/{diagram_set_id}/authoring-model",
        response=DiagramAuthoringContext,
        operation_id="bind_authoring_model",
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_authoring_context_content",
                parameters={"query.expected_revision": "revision"},
                source_inputs={"path.diagram_set_id": SirenSourceInput(location="path", name="diagram_set_id")},
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=200,
        summary="Replace a diagram set's authoring bindings",
        description="Replace the universal model and complete binding set against the expected context revision.",
    )
    def bind_authoring_model(
        self,
        request: HttpRequest,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        body: BindAuthoringModel,
    ) -> DiagramAuthoringContext:
        return DjangoRequest.resolve(request, DiagramsService).bind_authoring_model(diagram_set_id, body)

    @siren_follow_ups(
        http_get,
        "/{diagram_set_id}/authoring-model",
        response=DiagramAuthoringContext,
        operation_id="get_authoring_context",
        follow_ups={
            "content": SirenFollowUp(
                operation_id="read_authoring_context_content",
                parameters={"query.expected_revision": "revision"},
                source_inputs={"path.diagram_set_id": SirenSourceInput(location="path", name="diagram_set_id")},
                rel="item",
                scope=SirenScope.ENTITY,
            )
        },
        status=200,
        summary="Get a diagram set's authoring context",
        description="Return the pinned universal model, complete class bindings, and current context revision.",
    )
    def get_authoring_context(
        self,
        request: HttpRequest,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
    ) -> DiagramAuthoringContext:
        return DjangoRequest.resolve(request, DiagramsService).get_authoring_context(diagram_set_id)

    @SirenContinuation(
        http_get,
        "/{diagram_set_id}/authoring-model/content",
        response=AuthoringContentPage,
        operation_id="read_authoring_context_content",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "diagram_set_id": SirenSourceInput(location="path", name="diagram_set_id"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read authoring context content",
        description="Read one bounded page of revision-pinned model bindings and their universal model.",
    )
    def read_authoring_context_content(
        self,
        request: HttpRequest,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        query: Query[schemas.ReadAuthoringContextContent],
    ) -> AuthoringContentPage:
        return DjangoRequest.resolve(request, DiagramsService).read_authoring_context_content(
            diagram_set_id, query.expected_revision, query.offset, query.limit
        )

    @route.post(
        "",
        response={201: schemas.DiagramSet},
        operation_id="create_diagram_set",
        summary="Create a diagram set",
        description="Create a collection in which an agent can build diagrams for one topic.",
    )
    def create(self, request, body: schemas.CreateDiagramSet):
        diagram_set = DjangoRequest.resolve(request, DiagramsService).create_set(body.title, body.description)
        return Status(201, diagram_set)

    @siren_pagination(
        http_get,
        "",
        response=schemas.DiagramSetPage,
        operation_id="find_diagram_sets",
        continuation={
            "offset": "next_offset",
            "limit": "limit",
            "order_by": "order_by",
            "direction": "direction",
        },
        source_inputs={},
        item_follow_ups={
            "diagram_set": SirenItemFollowUp(
                operation_id="get_diagram_set",
                parameters={"path.diagram_set_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List diagram sets",
        description="Return one bounded page of diagram-set summaries.",
    )
    def find_all(self, request, query: Query[schemas.FindDiagramPage]):
        return DjangoRequest.resolve(request, DiagramsService).find_set_page(
            query.offset, query.limit, self.ordering(query)
        )

    @route.get(
        "/{diagram_set_id}",
        response=schemas.DiagramSet,
        operation_id="get_diagram_set",
        summary="Get a diagram set",
        description="Return a diagram set and the diagrams belonging to it.",
    )
    def get(
        self,
        request,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
    ):
        return DjangoRequest.resolve(request, DiagramsService).get_set(diagram_set_id)

    @route.put(
        "/{diagram_set_id}",
        response=schemas.DiagramSet,
        operation_id="update_diagram_set",
        summary="Replace diagram-set metadata",
        description="Replace the complete diagram-set title and description.",
    )
    def update(
        self,
        request,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        body: schemas.UpdateDiagramSet,
    ):
        return DjangoRequest.resolve(request, DiagramsService).update_set(
            diagram_set_id,
            body.title,
            body.description,
        )

    @route.delete(
        "/{diagram_set_id}",
        response={204: None},
        operation_id="delete_diagram_set",
        summary="Delete a diagram set",
        description="Delete a diagram set and all diagrams belonging to it.",
    )
    def delete(
        self,
        request,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
    ):
        DjangoRequest.resolve(request, DiagramsService).delete_set(diagram_set_id)
        return Status(204, None)

    @route.post(
        "/{diagram_set_id}/diagrams",
        response={201: schemas.Diagram},
        operation_id="create_diagram",
        summary="Create a diagram",
        description="Create an empty typed diagram in a diagram set.",
    )
    def create_diagram(
        self,
        request,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        body: schemas.CreateDiagram,
    ):
        diagram = DjangoRequest.resolve(request, DiagramsService).create_diagram(
            diagram_set_id,
            body.title,
            body.kind,
        )
        return Status(201, diagram)

    @route.post(
        "/{diagram_set_id}/diagram-batches",
        response={201: schemas.DiagramCommandBatchReceipt},
        operation_id="create_diagram_batch",
        summary="Create a diagram from a command batch",
        description=(
            "Create a non-ClassDiagram from an ordered command batch. For ClassDiagram, create an empty "
            "diagram, bind its declarations to the authoring model, then apply a command batch."
        ),
    )
    def create_diagram_batch(
        self,
        request,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        body: schemas.CreateDiagramBatch,
    ):
        receipt = DjangoRequest.resolve(request, DiagramsService).create_diagram_batch(
            diagram_set_id,
            body.title,
            body.kind,
            self.commands(body.commands),
        )
        return Status(201, receipt)

    @siren_pagination(
        http_get,
        "/{diagram_set_id}/diagrams",
        response=schemas.DiagramPage,
        operation_id="find_diagram_set_diagrams",
        continuation={
            "offset": "next_offset",
            "limit": "limit",
            "order_by": "order_by",
            "direction": "direction",
        },
        source_inputs={
            "diagram_set_id": SirenSourceInput(location="path", name="diagram_set_id"),
        },
        item_follow_ups={
            "diagram": SirenItemFollowUp(
                operation_id="get_diagram_set_diagram",
                parameters={"path.diagram_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                source_inputs={"diagram_set_id": SirenSourceInput(location="path", name="diagram_set_id")},
                item_collection="items",
            )
        },
        status=200,
        summary="List diagrams in a diagram set",
        description="Return one bounded page of diagrams belonging to one diagram set.",
    )
    def find_diagrams(
        self,
        request,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        query: Query[schemas.FindDiagramPage],
    ):
        return DjangoRequest.resolve(request, DiagramsService).find_diagram_set_page(
            diagram_set_id,
            query.offset,
            query.limit,
            self.ordering(query),
        )

    @siren_follow_ups(
        http_get,
        "/{diagram_set_id}/diagrams/{diagram_id}",
        response=schemas.Diagram,
        operation_id="get_diagram_set_diagram",
        follow_ups={
            "png": SirenFollowUp(
                operation_id="download_diagram_png",
                parameters={"query.expected_revision": "revision"},
                source_inputs={"path.diagram_id": SirenSourceInput(location="path", name="diagram_id")},
                rel="enclosure:download-png",
                scope=SirenScope.ENTITY,
            ),
            "source": SirenFollowUp(
                operation_id="read_diagram_content",
                parameters={
                    "path.diagram_id": "id",
                    "query.document": "source_document",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            ),
            "snapshot": SirenFollowUp(
                operation_id="read_diagram_content",
                parameters={
                    "path.diagram_id": "id",
                    "query.document": "snapshot_document",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            ),
        },
        status=200,
        summary="Get a diagram from a diagram set",
        description="Return a diagram only when it belongs to the selected diagram set.",
    )
    def get_diagram(
        self,
        request,
        diagram_set_id: Annotated[str, Path(description="Diagram set identifier.")],
        diagram_id: Annotated[str, Path(description="Diagram identifier.")],
    ):
        return DjangoRequest.resolve(request, DiagramsService).get_diagram_in_set(
            diagram_set_id,
            diagram_id,
        )


@api_controller("/diagrams", tags=["Diagrams"], permissions=[SecurityPermission])
class DiagramsController(DiagramCollectionController):
    @http_get(
        "/{diagram_id}/png",
        response=schemas.DiagramPng,
        operation_id="download_diagram_png",
        summary="Download diagram PNG",
        description=(
            "Render the complete revision-pinned diagram at 2x scale on white. "
            "Returns a PNG file by default; request application/json for base64 content and image metadata."
        ),
    )
    def download_png(
        self,
        request: HttpRequest,
        response: HttpResponse,
        diagram_id: Annotated[str, Path(description="Diagram identifier.")],
        query: Query[schemas.DownloadDiagramPng],
    ) -> DiagramPng | HttpResponse:
        artifact = DjangoRequest.resolve(request, DiagramsService).download_png(diagram_id, query.expected_revision)
        if request.get_preferred_type(["image/png", "application/json"]) == "image/png":
            return HttpResponse(
                b64decode(artifact.content),
                content_type=artifact.media_type,
                headers={
                    "Content-Disposition": content_disposition_header(True, artifact.filename),
                    "ETag": f'"{artifact.content_revision}"',
                    "Vary": "Accept",
                },
            )
        patch_vary_headers(response, ("Accept",))
        return artifact

    @siren_pagination(
        http_get,
        "",
        response=schemas.DiagramPage,
        operation_id="find_diagrams",
        continuation={
            "offset": "next_offset",
            "limit": "limit",
            "order_by": "order_by",
            "direction": "direction",
        },
        source_inputs={},
        item_follow_ups={
            "diagram": SirenItemFollowUp(
                operation_id="get_diagram",
                parameters={"path.diagram_id": "id"},
                rel="item",
                scope=SirenScope.ENTITY,
                item_collection="items",
            )
        },
        status=200,
        summary="List diagrams",
        description="Return one bounded page of diagram summaries.",
    )
    def find_all(self, request, query: Query[schemas.FindDiagramPage]):
        return DjangoRequest.resolve(request, DiagramsService).find_diagram_page(
            query.offset, query.limit, self.ordering(query)
        )

    @SirenContinuation(
        http_get,
        "/{diagram_id}/content",
        response=schemas.DiagramContent,
        operation_id="read_diagram_content",
        continuation={"offset": "next_offset", "limit": "limit"},
        source_inputs={
            "diagram_id": SirenSourceInput(location="path", name="diagram_id"),
            "document": SirenSourceInput(location="query", name="document"),
            "expected_revision": SirenSourceInput(location="query", name="expected_revision"),
        },
        summary="Read diagram content",
        description="Read one revision-pinned bounded page from a diagram's source or canonical snapshot.",
    )
    def read_content(
        self,
        request,
        diagram_id: Annotated[str, Path(description="Diagram identifier.")],
        query: Query[schemas.ReadDiagramContent],
    ):
        return DjangoRequest.resolve(request, DiagramsService).read_diagram_content(
            diagram_id,
            query.document,
            query.expected_revision,
            query.offset,
            query.limit,
        )

    @siren_follow_ups(
        http_get,
        "/{diagram_id}",
        response=schemas.Diagram,
        operation_id="get_diagram",
        follow_ups={
            "png": SirenFollowUp(
                operation_id="download_diagram_png",
                parameters={"query.expected_revision": "revision"},
                source_inputs={"path.diagram_id": SirenSourceInput(location="path", name="diagram_id")},
                rel="enclosure:download-png",
                scope=SirenScope.ENTITY,
            ),
            "source": SirenFollowUp(
                operation_id="read_diagram_content",
                parameters={
                    "path.diagram_id": "id",
                    "query.document": "source_document",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            ),
            "snapshot": SirenFollowUp(
                operation_id="read_diagram_content",
                parameters={
                    "path.diagram_id": "id",
                    "query.document": "snapshot_document",
                    "query.expected_revision": "revision",
                },
                rel="item",
                scope=SirenScope.ENTITY,
            ),
        },
        status=200,
        summary="Get a diagram",
        description="Return a diagram's canonical snapshot and Mermaid source when renderable.",
    )
    def get(self, request, diagram_id: Annotated[str, Path(description="Diagram identifier.")]):
        return DjangoRequest.resolve(request, DiagramsService).get_diagram(diagram_id)

    @route.patch(
        "/{diagram_id}",
        response=schemas.Diagram,
        operation_id="update_diagram",
        summary="Update a diagram",
        description="Replace diagram metadata without changing its canonical Mermaiden snapshot.",
    )
    def update(
        self,
        request,
        diagram_id: Annotated[str, Path(description="Diagram identifier.")],
        body: schemas.UpdateDiagram,
    ):
        return DjangoRequest.resolve(request, DiagramsService).update_diagram(
            diagram_id,
            body.expected_revision,
            body.title,
        )

    @route.delete(
        "/{diagram_id}",
        response={204: None},
        operation_id="delete_diagram",
        summary="Delete a diagram",
        description="Delete a diagram from its set.",
    )
    def delete(self, request, diagram_id: Annotated[str, Path(description="Diagram identifier.")]):
        DjangoRequest.resolve(request, DiagramsService).delete_diagram(diagram_id)
        return Status(204, None)

    @route.post(
        "/{diagram_id}/commands",
        response=schemas.Diagram,
        operation_id="apply_diagram_command",
        summary="Apply a diagram command",
        description="Apply one catalog command and persist its snapshot and source when renderable.",
    )
    def apply_command(
        self,
        request,
        diagram_id: Annotated[str, Path(description="Diagram identifier.")],
        body: schemas.ApplyDiagramCommand,
    ):
        return DjangoRequest.resolve(request, DiagramsService).apply_command(
            diagram_id,
            body.expected_revision,
            DiagramCommand(operation=body.operation, arguments=body.arguments),
        )

    @route.post(
        "/{diagram_id}/command-batches",
        response=schemas.DiagramCommandBatchReceipt,
        operation_id="apply_diagram_command_batch",
        summary="Apply a diagram command batch",
        description="Apply an ordered command batch atomically and return a compact mutation receipt.",
    )
    def apply_command_batch(
        self,
        request,
        diagram_id: Annotated[str, Path(description="Diagram identifier.")],
        body: schemas.ApplyDiagramCommandBatch,
    ):
        return DjangoRequest.resolve(request, DiagramsService).apply_command_batch(
            diagram_id,
            body.expected_revision,
            self.commands(body.commands),
        )
