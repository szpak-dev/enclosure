from dataclasses import dataclass

from pydantic import JsonValue
from wireup import injectable

from .extractors.class_diagram import ClassStructureExtractor
from .extractors.tree import TreeStructureExtractor
from .model import ClassStructureContract, TreeStructureContract


@injectable
@dataclass(frozen=True)
class DiagramStructureService:
    trees: TreeStructureExtractor
    classes: ClassStructureExtractor

    def tree_structure(
        self, snapshot: dict[str, JsonValue], snapshot_version: int, registry_fingerprint: str
    ) -> TreeStructureContract:
        return self.trees.extract(snapshot, snapshot_version, registry_fingerprint)

    def class_structure(
        self, snapshot: dict[str, JsonValue], snapshot_version: int, registry_fingerprint: str
    ) -> ClassStructureContract:
        return self.classes.extract(snapshot, snapshot_version, registry_fingerprint)
