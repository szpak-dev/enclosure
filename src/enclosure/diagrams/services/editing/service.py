from dataclasses import dataclass

from django.db import transaction
from django.db.models import QuerySet
from wireup import injectable

from ...contracts.structure.model import StructuralDiagramKind

from ...errors import DiagramsError
from ...models import Diagram, DiagramOrdering
from ..contracts.authoring.service import DiagramAuthoringService
from ..diagram_sets.service import DiagramSetService
from ..mermaiden.model import DiagramCommand
from ..mermaiden.service import MermaidenService
from ..repository import DiagramsRepository
from .model import DiagramBatchReceipt, DiagramPage


@injectable
@dataclass(frozen=True)
class DiagramEditingService:
    repository: DiagramsRepository
    authoring: DiagramAuthoringService
    diagram_sets: DiagramSetService
    mermaiden: MermaidenService

    def create(self, diagram_set_id: str, title: str, kind: str) -> Diagram:
        self.diagram_sets.get(diagram_set_id)
        diagram_id = self.repository.allocate_diagram_id()
        diagram = self.mermaiden.create(kind)
        state = self.mermaiden.capture(diagram)
        with transaction.atomic():
            return self.repository.create_diagram(diagram_id, diagram_set_id, title, kind, state.snapshot, state.source)

    def create_batch(
        self, diagram_set_id: str, title: str, kind: str, commands: tuple[DiagramCommand, ...]
    ) -> DiagramBatchReceipt:
        self.diagram_sets.get(diagram_set_id)
        diagram_id = self.repository.allocate_diagram_id()
        diagram = self.mermaiden.create(kind)
        if kind == StructuralDiagramKind.CLASS_DIAGRAM:
            context = self.authoring.models.get_context(diagram_set_id)
            self.mermaiden.apply_batch(diagram, commands)
            self.authoring.validate(diagram_id, diagram, context)
            state = self.mermaiden.capture(diagram)
            with transaction.atomic():
                self.authoring.assert_current(diagram_set_id, context.revision)
                created = self.repository.create_diagram(
                    diagram_id, diagram_set_id, title, kind, state.snapshot, state.source
                )
        else:
            self.mermaiden.apply_batch(diagram, commands)
            state = self.mermaiden.capture(diagram)
            with transaction.atomic():
                created = self.repository.create_diagram(
                    diagram_id, diagram_set_id, title, kind, state.snapshot, state.source
                )
        return DiagramBatchReceipt(diagram_id=str(created.id), revision=created.revision, applied_count=len(commands))

    def get(self, id: str) -> Diagram:
        return self.repository.get_diagram(id)

    def rename(self, id: str, expected_revision: int, title: str) -> Diagram:
        return self.repository.rename_diagram(id, expected_revision, title)

    def get_in_set(self, diagram_set_id: str, id: str) -> Diagram:
        return self.repository.get_diagram_in_set(diagram_set_id, id)

    def find_all(self) -> QuerySet[Diagram]:
        return self.repository.find_all_diagrams()

    def find_page(self, offset: int, limit: int, ordering: DiagramOrdering) -> DiagramPage:
        diagrams = tuple(self.repository.find_diagram_page(offset, limit, ordering))
        items = diagrams[:limit]
        return DiagramPage(
            items=items,
            has_more=len(diagrams) > limit,
            next_offset=offset + len(items),
            limit=limit,
            order_by=ordering.field,
            direction=ordering.direction,
        )

    def find_in_set(self, diagram_set_id: str) -> QuerySet[Diagram]:
        self.diagram_sets.get(diagram_set_id)
        return self.repository.find_diagrams_in_set(diagram_set_id)

    def find_in_set_page(
        self,
        diagram_set_id: str,
        offset: int,
        limit: int,
        ordering: DiagramOrdering,
    ) -> DiagramPage:
        self.diagram_sets.get(diagram_set_id)
        diagrams = tuple(self.repository.find_diagram_set_page(diagram_set_id, offset, limit, ordering))
        items = diagrams[:limit]
        return DiagramPage(
            items=items,
            has_more=len(diagrams) > limit,
            next_offset=offset + len(items),
            limit=limit,
            order_by=ordering.field,
            direction=ordering.direction,
        )

    def apply(self, id: str, expected_revision: int, command: DiagramCommand) -> Diagram:
        return self.mutate(id, expected_revision, (command,))

    def apply_batch(self, id: str, expected_revision: int, commands: tuple[DiagramCommand, ...]) -> DiagramBatchReceipt:
        updated = self.mutate(id, expected_revision, commands)
        return DiagramBatchReceipt(diagram_id=str(updated.id), revision=updated.revision, applied_count=len(commands))

    def mutate(self, id: str, expected_revision: int, commands: tuple[DiagramCommand, ...]) -> Diagram:
        stored = self.get(id)
        if stored.revision != expected_revision:
            raise DiagramsError(f"Diagram {id!r} revision conflict.")
        diagram = self.mermaiden.restore(stored.snapshot)
        if stored.kind == StructuralDiagramKind.CLASS_DIAGRAM:
            context = self.authoring.models.get_context(str(stored.diagram_set_id))
            self.mermaiden.apply_batch(diagram, commands)
            self.authoring.validate(id, diagram, context)
            state = self.mermaiden.capture(diagram)
            with transaction.atomic():
                self.authoring.assert_current(str(stored.diagram_set_id), context.revision)
                return self.repository.replace_diagram_content(id, expected_revision, state.snapshot, state.source)
        self.mermaiden.apply_batch(diagram, commands)
        state = self.mermaiden.capture(diagram)
        with transaction.atomic():
            return self.repository.replace_diagram_content(id, expected_revision, state.snapshot, state.source)

    def delete(self, id: str) -> None:
        self.repository.delete_diagram(id)
