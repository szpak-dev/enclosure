from dataclasses import dataclass

from django.db.models import QuerySet
from pydantic import JsonValue
from wireup import injectable

from ...shared.contracts.architecture import ArchitectureContractDiagramContract
from ...shared.contracts.authoring import (
    AuthoringContentPage,
    BindAuthoringModel,
    DeclarationModelBinding,
    DiagramAuthoringContext,
    PublishUniversalModel,
)
from ...shared.contracts.snapshot import DiagramContractSnapshot
from ...shared.contracts.structure import ClassStructureContract, TreeStructureContract
from ...shared.contracts.universal import UniversalContractModel
from ..api.schemas import (
    ApplyDiagramCommand,
    ApplyDiagramCommandBatch,
    CreateDiagram,
    CreateDiagramBatch,
    CreateDiagramSet,
    FindDiagramPage,
    UpdateDiagram,
    UpdateDiagramSet,
)
from ..models import Diagram, DiagramOrderField, DiagramOrdering, DiagramSet, SortDirection
from .catalog import DiagramCatalogService, DiagramKindContentPage
from .content import DiagramContentDocument, DiagramContentPage, DiagramContentService
from .contracts.authoring.content import AuthoringContentService
from .contracts.authoring.model_service import UniversalModelService
from .contracts.service import DiagramContractService
from .contracts.structure.service import DiagramStructureService
from .diagram_sets.model import DiagramSetPage
from .diagram_sets.service import DiagramSetService
from .editing.model import DiagramBatchReceipt, DiagramPage
from .editing.service import DiagramEditingService
from .mermaiden.model import DiagramCommand
from .png import DiagramPng, DiagramPngService


@injectable
@dataclass(frozen=True)
class DiagramsService:
    catalog: DiagramCatalogService
    content: DiagramContentService
    contracts: DiagramContractService
    models: UniversalModelService
    authoring_content: AuthoringContentService
    structure: DiagramStructureService
    diagram_sets: DiagramSetService
    editing: DiagramEditingService
    png: DiagramPngService

    def archived_source(self, diagram: ArchitectureContractDiagramContract) -> str:
        return self.structure.archived_source(diagram)

    def download_png(self, diagram_id: str, expected_revision: int) -> DiagramPng:
        return self.png.read(diagram_id, expected_revision)

    def find_kinds(self) -> tuple[dict[str, str], ...]:
        return self.catalog.find_kinds()

    def describe_kind(self, kind: str) -> dict[str, object]:
        return self.catalog.describe_kind(kind)

    def read_kind_content(
        self,
        kind: str,
        expected_revision: str,
        offset: int,
        limit: int,
    ) -> DiagramKindContentPage:
        return self.catalog.read_content(kind, expected_revision, offset, limit)

    def get_command_schema(self, kind: str, operation: str) -> dict[str, object]:
        return self.catalog.get_command_schema(kind, operation)

    def create_set(self, input: CreateDiagramSet) -> DiagramSet:
        return self.diagram_sets.create(input.title, input.description)

    def get_set(self, id: str) -> DiagramSet:
        return self.diagram_sets.get(id)

    def find_all_sets(self) -> QuerySet[DiagramSet]:
        return self.diagram_sets.find_all()

    def find_set_page(self, input: FindDiagramPage) -> DiagramSetPage:
        ordering = DiagramOrdering(
            field=DiagramOrderField(input.order_by),
            direction=SortDirection(input.direction),
        )
        return self.diagram_sets.find_page(input.offset, input.limit, ordering)

    def update_set(self, id: str, input: UpdateDiagramSet) -> DiagramSet:
        return self.diagram_sets.replace(id, input.title, input.description)

    def delete_set(self, id: str) -> None:
        self.diagram_sets.delete(id)

    def create_diagram(self, diagram_set_id: str, input: CreateDiagram) -> Diagram:
        return self.editing.create(diagram_set_id, input.title, input.kind)

    def create_diagram_batch(
        self,
        diagram_set_id: str,
        input: CreateDiagramBatch,
    ) -> DiagramBatchReceipt:
        commands = tuple(
            DiagramCommand(operation=command.operation, arguments=command.arguments) for command in input.commands
        )
        return self.editing.create_batch(diagram_set_id, input.title, input.kind, commands)

    def get_diagram(self, id: str) -> Diagram:
        return self.editing.get(id)

    def resolve_contract_snapshot(
        self,
        diagram_set_id: str,
        diagram_id: str,
        expected_revision: int,
    ) -> DiagramContractSnapshot:
        return self.contracts.resolve(diagram_set_id, diagram_id, expected_revision)

    def tree_structure(
        self, snapshot: dict[str, JsonValue], snapshot_version: int, registry_fingerprint: str
    ) -> TreeStructureContract:
        return self.structure.tree_structure(snapshot, snapshot_version, registry_fingerprint)

    def class_structure(
        self,
        diagram_id: str,
        snapshot: dict[str, JsonValue],
        snapshot_version: int,
        registry_fingerprint: str,
        context: DiagramAuthoringContext,
    ) -> ClassStructureContract:
        return self.structure.class_structure(diagram_id, snapshot, snapshot_version, registry_fingerprint, context)

    def publish_universal_model(self, input: PublishUniversalModel) -> UniversalContractModel:
        return self.models.publish(input)

    def initialize_authoring_model(
        self, diagram_set_id: str, model_revision: str, bindings: tuple[DeclarationModelBinding, ...]
    ) -> DiagramAuthoringContext:
        return self.models.initialize(diagram_set_id, model_revision, bindings)

    def bind_authoring_model(self, diagram_set_id: str, input: BindAuthoringModel) -> DiagramAuthoringContext:
        return self.models.bind(diagram_set_id, input)

    def get_authoring_context(self, diagram_set_id: str) -> DiagramAuthoringContext:
        return self.models.get_context(diagram_set_id)

    def read_universal_model_content(self, model_revision: str, offset: int, limit: int) -> AuthoringContentPage:
        return self.authoring_content.read_model(model_revision, offset, limit)

    def read_authoring_context_content(
        self, diagram_set_id: str, expected_revision: str, offset: int, limit: int
    ) -> AuthoringContentPage:
        return self.authoring_content.read_context(diagram_set_id, expected_revision, offset, limit)

    def read_diagram_content(
        self,
        id: str,
        document: str,
        expected_revision: int,
        offset: int,
        limit: int,
    ) -> DiagramContentPage:
        return self.content.read(
            id,
            DiagramContentDocument(document),
            expected_revision,
            offset,
            limit,
        )

    def update_diagram(self, id: str, input: UpdateDiagram) -> Diagram:
        return self.editing.rename(id, input.expected_revision, input.title)

    def get_diagram_in_set(self, diagram_set_id: str, id: str) -> Diagram:
        return self.editing.get_in_set(diagram_set_id, id)

    def find_all_diagrams(self) -> QuerySet[Diagram]:
        return self.editing.find_all()

    def find_diagram_page(self, input: FindDiagramPage) -> DiagramPage:
        ordering = DiagramOrdering(
            field=DiagramOrderField(input.order_by),
            direction=SortDirection(input.direction),
        )
        return self.editing.find_page(input.offset, input.limit, ordering)

    def find_diagrams_in_set(self, diagram_set_id: str) -> QuerySet[Diagram]:
        return self.editing.find_in_set(diagram_set_id)

    def find_diagram_set_page(self, diagram_set_id: str, input: FindDiagramPage) -> DiagramPage:
        ordering = DiagramOrdering(
            field=DiagramOrderField(input.order_by),
            direction=SortDirection(input.direction),
        )
        return self.editing.find_in_set_page(diagram_set_id, input.offset, input.limit, ordering)

    def apply_command(
        self,
        id: str,
        input: ApplyDiagramCommand,
    ) -> Diagram:
        command = DiagramCommand(operation=input.operation, arguments=input.arguments)
        return self.editing.apply(id, input.expected_revision, command)

    def apply_command_batch(
        self,
        id: str,
        input: ApplyDiagramCommandBatch,
    ) -> DiagramBatchReceipt:
        commands = tuple(
            DiagramCommand(operation=command.operation, arguments=command.arguments) for command in input.commands
        )
        return self.editing.apply_batch(id, input.expected_revision, commands)

    def delete_diagram(self, id: str) -> None:
        self.editing.delete(id)
