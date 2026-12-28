from dataclasses import dataclass
from http import HTTPStatus

from pydantic import JsonValue

from .api import Api, RemoteApi
from .documents import Document, Documents


@dataclass(frozen=True)
class Authoring:
    api: Api | RemoteApi
    documents: Documents
    diagram_set_id: str
    model: dict[str, JsonValue]

    def context(self) -> dict[str, JsonValue]:
        return self.api.get(f"/api/diagram-sets/{self.diagram_set_id}/authoring-model")

    def empty(self, kind: str = "classDiagram") -> dict[str, JsonValue]:
        return self.api.post(
            f"/api/diagram-sets/{self.diagram_set_id}/diagrams", {"title": "Example diagram", "kind": kind}
        )

    def diagram(self, diagram_id: str) -> dict[str, JsonValue]:
        return self.api.get(f"/api/diagrams/{diagram_id}")

    def bind(self, bindings: list[JsonValue]) -> dict[str, JsonValue]:
        return self.replace_context(self.context(), bindings)

    def replace_context(self, context: dict[str, JsonValue], bindings: list[JsonValue]) -> dict[str, JsonValue]:
        return self.api.put(
            f"/api/diagram-sets/{self.diagram_set_id}/authoring-model",
            {
                "expected_context_revision": context["revision"],
                "model_revision": self.model["revision"],
                "bindings": bindings,
            },
        )

    def apply(
        self, diagram: dict[str, JsonValue], commands: list[JsonValue], status: HTTPStatus = HTTPStatus.OK
    ) -> dict[str, JsonValue]:
        return self.api.post(
            f"/api/diagrams/{diagram['id']}/command-batches",
            {
                "expected_revision": diagram["revision"],
                "commands": commands,
            },
            status,
        )

    def classes(self, document: Document = Document.CLASS) -> dict[str, JsonValue]:
        seed = self.documents.read(document)
        diagram = self.empty()
        bindings = [
            {"diagram_id": diagram["id"], "class_element_id": item["element_id"], "identity": item["identity"]}
            for item in seed["classes"]
        ]
        context = self.context()
        self.replace_context(context, context["bindings"] + bindings)
        self.apply(diagram, seed["commands"])
        return self.diagram(diagram["id"])

    def tree(self, filename: str) -> dict[str, JsonValue]:
        receipt = self.api.post(
            f"/api/diagram-sets/{self.diagram_set_id}/diagram-batches",
            {
                "title": "Example files",
                "kind": "treeView-beta",
                "commands": [{"operation": "add_file", "arguments": {"id": "example-file", "label": filename}}],
            },
        )
        return self.diagram(receipt["diagram_id"])
