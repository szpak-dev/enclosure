from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.architecture import ArchitectureContractDiagramContract
from .....shared.contracts.authoring import DiagramAuthoringContext
from .....shared.contracts.snapshot import DiagramContractSnapshot
from .....shared.contracts.structure import ClassStructureContract, TreeStructureContract
from ...facade import DiagramsService


@injectable
@dataclass(frozen=True)
class DiagramContractAdapter:
    diagrams: DiagramsService

    def authoring_context(self, diagram_set_id: str) -> DiagramAuthoringContext:
        return self.diagrams.get_authoring_context(diagram_set_id)

    def archived_source(self, diagram: ArchitectureContractDiagramContract) -> str:
        return self.diagrams.archived_source(diagram)

    def tree(self, diagram: ArchitectureContractDiagramContract) -> TreeStructureContract:
        return self.diagrams.tree_structure(diagram.snapshot, diagram.snapshot_version, diagram.registry_fingerprint)

    def classes(
        self, diagram: ArchitectureContractDiagramContract, context: DiagramAuthoringContext
    ) -> ClassStructureContract:
        return self.diagrams.class_structure(
            diagram.diagram_id, diagram.snapshot, diagram.snapshot_version, diagram.registry_fingerprint, context
        )

    def resolve(self, diagram_set_id: str, diagram_id: str, expected_revision: int) -> DiagramContractSnapshot:
        return self.diagrams.resolve_contract_snapshot(diagram_set_id, diagram_id, expected_revision)
