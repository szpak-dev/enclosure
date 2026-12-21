from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile

from pydantic import JsonValue

from .fixtures import Document, Factory, Project


@dataclass(frozen=True)
class Files:
    project: Project

    @property
    def root(self) -> Path:
        return self.project.root / "templates"

    def install(self, name: str = "example.html") -> Path:
        self.root.mkdir(exist_ok=True)
        target = self.root / name
        copyfile(Path(__file__).parents[1] / "fixtures/conformance/example.html", target)
        return target

    def tree(self, document: Document) -> dict[str, JsonValue]:
        receipt = self.project.api.post(
            f"/api/diagram-sets/{self.project.authoring.diagram_set_id}/diagram-batches",
            self.project.documents.read(document),
        )
        return self.project.authoring.diagram(receipt["diagram_id"])

    def unit(self) -> dict[str, JsonValue]:
        tree = self.tree(Document.TEMPLATE_TREE)
        source = self.tree(Document.SOURCE_TREE)
        classes = self.project.authoring.classes()
        unit = deepcopy(self.project.unit)
        self.project.inventory["roots"][0]["source_root"] = "."
        scope = unit["correspondence"]["scopes"][0]
        scope["root"] = "."
        unit["correspondence"] = Factory(self.project.api, self.project.documents).configuration(
            self.project.authoring.model["revision"], [scope], []
        )
        unit.update(
            key="templates",
            source_root=".",
            diagrams=[
                {"diagram_id": tree["id"], "expected_revision": tree["revision"], "kind": "treeView-beta"},
                {"diagram_id": source["id"], "expected_revision": source["revision"], "kind": "treeView-beta"},
                {"diagram_id": classes["id"], "expected_revision": classes["revision"], "kind": "classDiagram"},
            ],
            placements=[{**unit["placements"][0], "class_diagram_id": classes["id"], "tree_diagram_id": source["id"]}],
            authoring=self.project.authoring.context(),
        )
        return unit
