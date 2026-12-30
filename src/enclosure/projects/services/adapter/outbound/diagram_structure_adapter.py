from dataclasses import dataclass

from django.core.exceptions import ObjectDoesNotExist
from wireup import injectable

from .....diagrams.services.adapter.inbound.diagram_contract_adapter import DiagramContractAdapter
from .....shared.contracts.architecture import ArchitectureContractDiagramContract
from .....shared.contracts.authoring import DiagramAuthoringContext
from .....shared.contracts.snapshot import DiagramContractSnapshot
from .....shared.contracts.structure import ClassStructureContract, TreeStructureContract
from .....shared.errors import DomainError
from ....errors import ProjectsError


@injectable
@dataclass(frozen=True)
class DiagramStructureAdapter:
    diagrams: DiagramContractAdapter

    def authoring_context(self, diagram_set_id: str) -> DiagramAuthoringContext:
        return self.diagrams.authoring_context(diagram_set_id)

    def archived_source(self, diagram: ArchitectureContractDiagramContract) -> str:
        try:
            return self.diagrams.archived_source(diagram)
        except DomainError as error:
            raise ProjectsError("Accepted diagram could not be rendered.") from error

    def tree(self, diagram: ArchitectureContractDiagramContract) -> TreeStructureContract:
        try:
            return self.diagrams.tree(diagram)
        except DomainError as error:
            raise ProjectsError("Architecture tree contract could not be read.") from error

    def classes(
        self, diagram: ArchitectureContractDiagramContract, context: DiagramAuthoringContext
    ) -> ClassStructureContract:
        try:
            return self.diagrams.classes(diagram, context)
        except DomainError as error:
            raise ProjectsError("Architecture class contract could not be read.") from error

    def resolve(self, diagram_set_id: str, diagram_id: str, expected_revision: int) -> DiagramContractSnapshot:
        try:
            return self.diagrams.resolve(diagram_set_id, diagram_id, expected_revision)
        except (DomainError, ObjectDoesNotExist) as error:
            raise ProjectsError(
                f"Architecture diagram {diagram_id!r} could not be resolved at revision {expected_revision}."
            ) from error
