from dataclasses import dataclass

from django.core.exceptions import ObjectDoesNotExist
from wireup import injectable

from ....diagrams.errors import DiagramsError
from ....diagrams.services.facade import DiagramsService
from ....shared.contracts.architecture import ArchitectureContractDiagramContract
from ....shared.contracts.authoring import DiagramAuthoringContext
from ....shared.contracts.snapshot import DiagramContractSnapshot
from ....shared.contracts.structure import ClassStructureContract, TreeStructureContract
from ...errors import ProjectsError


@injectable
@dataclass(frozen=True)
class DiagramStructureAdapter:
    diagrams: DiagramsService

    def archived_source(self, diagram: ArchitectureContractDiagramContract) -> str:
        try:
            return self.diagrams.archived_source(diagram)
        except DiagramsError as error:
            raise ProjectsError("Accepted diagram could not be rendered.") from error

    def tree(self, diagram: ArchitectureContractDiagramContract) -> TreeStructureContract:
        try:
            return self.diagrams.tree_structure(
                diagram.snapshot, diagram.snapshot_version, diagram.registry_fingerprint
            )
        except DiagramsError as error:
            raise ProjectsError("Architecture tree contract could not be read.") from error

    def classes(
        self, diagram: ArchitectureContractDiagramContract, context: DiagramAuthoringContext
    ) -> ClassStructureContract:
        try:
            return self.diagrams.class_structure(
                diagram.diagram_id, diagram.snapshot, diagram.snapshot_version, diagram.registry_fingerprint, context
            )
        except DiagramsError as error:
            raise ProjectsError("Architecture class contract could not be read.") from error

    def resolve(self, diagram_set_id: str, diagram_id: str, expected_revision: int) -> DiagramContractSnapshot:
        try:
            return self.diagrams.resolve_contract_snapshot(diagram_set_id, diagram_id, expected_revision)
        except (DiagramsError, ObjectDoesNotExist) as error:
            raise ProjectsError(
                f"Architecture diagram {diagram_id!r} could not be resolved at revision {expected_revision}."
            ) from error
