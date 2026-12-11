from dataclasses import dataclass

from mermaiden.diagrams.domain import DiagramModel
from wireup import injectable

from .....shared.contracts.authoring import DiagramAuthoringContext
from .....shared.contracts.universal import StructuralDiagramKind
from ....errors import DiagramsError
from ..structure.compiler import UniversalContractCompiler
from .model_service import UniversalModelService


@injectable
@dataclass(frozen=True)
class DiagramAuthoringService:
    models: UniversalModelService
    compiler: UniversalContractCompiler

    def validate(self, diagram_id: str, diagram: DiagramModel, context: DiagramAuthoringContext) -> None:
        if diagram.kind == StructuralDiagramKind.CLASS_DIAGRAM:
            self.compiler.classes(diagram_id, diagram, context)
        elif diagram.kind == StructuralDiagramKind.TREE_VIEW:
            self.compiler.tree(diagram)

    def assert_current(self, diagram_set_id: str, expected_context_revision: str) -> None:
        current = self.models.lock_context(diagram_set_id)
        if current.revision != expected_context_revision:
            raise DiagramsError("Authoring context changed while preparing the diagram write.")
