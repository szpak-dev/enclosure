from dataclasses import dataclass

from pydantic import JsonValue
from wireup import injectable

from .....shared.contracts.architecture import ArchitectureContractDiagramContract
from .....shared.contracts.authoring import DiagramAuthoringContext
from .....shared.contracts.structure import ClassStructureContract, TreeStructureContract
from .....shared.contracts.universal import StructuralDiagramKind
from ....errors import DiagramsError
from ...mermaiden.service import MermaidenService
from .compiler import UniversalContractCompiler


@injectable
@dataclass(frozen=True)
class DiagramStructureService:
    mermaiden: MermaidenService
    compiler: UniversalContractCompiler

    def archived_source(self, diagram: ArchitectureContractDiagramContract) -> str:
        self.validate_identity(diagram.snapshot, diagram.snapshot_version, diagram.registry_fingerprint, diagram.kind)
        return self.mermaiden.render_source(self.mermaiden.restore(diagram.snapshot))

    def tree_structure(
        self, snapshot: dict[str, JsonValue], snapshot_version: int, registry_fingerprint: str
    ) -> TreeStructureContract:
        self.validate_identity(snapshot, snapshot_version, registry_fingerprint, StructuralDiagramKind.TREE_VIEW)
        return self.compiler.tree(self.mermaiden.restore(snapshot))

    def class_structure(
        self,
        diagram_id: str,
        snapshot: dict[str, JsonValue],
        snapshot_version: int,
        registry_fingerprint: str,
        context: DiagramAuthoringContext,
    ) -> ClassStructureContract:
        self.validate_identity(snapshot, snapshot_version, registry_fingerprint, StructuralDiagramKind.CLASS_DIAGRAM)
        return self.compiler.classes(diagram_id, self.mermaiden.restore(snapshot), context)

    def validate_identity(
        self,
        snapshot: dict[str, JsonValue],
        snapshot_version: int,
        registry_fingerprint: str,
        kind: StructuralDiagramKind,
    ) -> None:
        identity = self.mermaiden.snapshot_contract_identity(kind)
        if snapshot["kind"] != kind or snapshot["version"] != snapshot_version:
            raise DiagramsError("Archived diagram snapshot does not match its accepted evidence.")
        if identity.snapshot_version != snapshot_version or identity.registry_fingerprint != registry_fingerprint:
            raise DiagramsError("Archived diagram snapshot contract is not supported by this runtime.")
