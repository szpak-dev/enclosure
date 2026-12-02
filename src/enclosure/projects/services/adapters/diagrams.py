from dataclasses import dataclass

from django.core.exceptions import ObjectDoesNotExist
from wireup import injectable

from enclosure.diagrams.errors import DiagramsError
from enclosure.diagrams.services.contracts.model import DiagramContractSnapshot
from enclosure.diagrams.services.contracts.structure.model import ClassStructureContract, TreeStructureContract
from enclosure.diagrams.services.facade import DiagramsService

from ...errors import ProjectsError
from ..architecture_contracts.model import ArchitectureContractDiagramContract


@injectable
@dataclass(frozen=True)
class DiagramStructureAdapter:
    diagrams: DiagramsService

    def tree(self, diagram: ArchitectureContractDiagramContract) -> TreeStructureContract:
        try:
            return self.diagrams.tree_structure(
                diagram.snapshot, diagram.snapshot_version, diagram.registry_fingerprint
            )
        except DiagramsError as error:
            raise ProjectsError("Architecture tree contract could not be read.") from error

    def classes(self, diagram: ArchitectureContractDiagramContract) -> ClassStructureContract:
        try:
            return self.diagrams.class_structure(
                diagram.snapshot, diagram.snapshot_version, diagram.registry_fingerprint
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
