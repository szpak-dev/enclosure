import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from django.db import transaction
from pydantic import JsonValue

from .api import Api, RemoteApi
from .authoring import Authoring
from .documents import Document, Documents, Language, Source
from .project import Project


@dataclass(frozen=True)
class DependencyNames:
    category: str = "Example guidance"
    tag: str = "example"
    record: str = "Example guidance"
    scaffolding: str = "Example package"


@dataclass(frozen=True)
class Factory:
    api: Api | RemoteApi
    documents: Documents
    names: DependencyNames = DependencyNames()

    @contextmanager
    def seed(
        self,
        root: Path,
        document: Document = Document.CLASS,
        source: Source = Source.BASELINE,
        language: Language = Language.PYTHON,
    ) -> Iterator[Project]:
        with transaction.atomic():
            try:
                yield self.project(root, language, document, source)
            finally:
                transaction.set_rollback(True)

    def authoring(self, document: Document = Document.MODEL) -> Authoring:
        model = self.api.post("/api/diagrams/universal-models", self.documents.read(document))
        diagram_set = self.api.post(
            "/api/diagram-sets", {"title": "Example conformance", "description": "Example structural contract."}
        )
        self.api.post(
            f"/api/diagram-sets/{diagram_set['id']}/authoring-model",
            {"model_revision": model["revision"], "bindings": []},
        )
        return Authoring(self.api, self.documents, diagram_set["id"], model)

    def dependencies(self) -> dict[str, str]:
        category = self.api.post(
            "/api/records/categories", {"title": self.names.category, "content_schema": {"type": "object"}}
        )
        tag = self.api.post("/api/records/tags", {"name": self.names.tag})
        record = self.api.post(
            "/api/records",
            {
                "title": self.names.record,
                "content": {},
                "category_id": category["id"],
                "tag_ids": [tag["id"]],
                "resources": [],
            },
        )
        scaffolding = self.api.post(
            "/api/scaffoldings",
            {
                "language_id": "python",
                "name": self.names.scaffolding,
                "description": "Example package.",
                "spec": {
                    "language": "python",
                    "variables": [],
                    "templates": [{"path": "src/example/__init__.py", "content": "", "write_mode": "overwrite"}],
                },
            },
        )
        return {"record_id": record["id"], "scaffolding_id": scaffolding["id"]}

    def scope(self, language: Language) -> dict[str, JsonValue]:
        return {
            "key": language,
            "root": "src/example",
            "profile": self.documents.profile(language),
            "language": language,
            "language_version": {"kind": "UnknownSourceVersion"},
            "dialect": {"kind": "UnknownSourceVersion"},
            "scan_policy": {"excluded_patterns": [], "follow_symlinks": False},
        }

    def configuration(
        self, revision: str, scopes: list[JsonValue], bindings: list[JsonValue], vocabulary: str = "v1"
    ) -> dict[str, JsonValue]:
        content = {
            "model_revision": revision,
            "vocabulary_revision": vocabulary,
            "scopes": [
                json.dumps(item, ensure_ascii=False, separators=(",", ":"))
                for item in sorted(scopes, key=lambda item: item["key"])
            ],
            "nominal_bindings": [
                json.dumps(item, ensure_ascii=False, separators=(",", ":"))
                for item in sorted(bindings, key=lambda item: item["id"])
            ],
        }
        digest = sha256(
            json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest()
        return {
            "model_revision": revision,
            "vocabulary_revision": vocabulary,
            "scopes": scopes,
            "nominal_bindings": bindings,
            "digest": digest,
        }

    def unit(
        self,
        authoring: Authoring,
        tree: dict[str, JsonValue],
        classes: dict[str, JsonValue],
        scope: dict[str, JsonValue],
    ) -> dict[str, JsonValue]:
        return {
            "key": "example",
            "diagram_set_id": authoring.diagram_set_id,
            "source_root": "src/example",
            "diagrams": [
                {"diagram_id": tree["id"], "expected_revision": tree["revision"], "kind": "treeView-beta"},
                {"diagram_id": classes["id"], "expected_revision": classes["revision"], "kind": "classDiagram"},
            ],
            "placements": [
                {
                    "class_diagram_id": classes["id"],
                    "class_element_id": "example-service",
                    "tree_diagram_id": tree["id"],
                    "file_element_id": "example-file",
                    "scope_key": scope["key"],
                    "source_owner": [],
                }
            ],
            "correspondence": self.configuration(authoring.model["revision"], [scope], [], self.documents.vocabulary),
            "authoring": authoring.context(),
            "omitted_facets": [],
        }

    def project(
        self,
        root: Path,
        language: Language = Language.PYTHON,
        document: Document = Document.CLASS,
        source: Source = Source.BASELINE,
    ) -> Project:
        installed = self.documents.install(root, language, source)
        dependencies = self.dependencies()
        resolution = self.api.post(
            "/api/projects",
            {
                "discovery": {
                    "root": str(root),
                    "stack": {"language": language, "language_version": "", "package_manager": "example"},
                },
                "architecture_root": str(root),
                "boundaries_yaml": "excluded_patterns: ['**/.dev']",
                "shape_yaml": "shape: {realms: [{name: example, match: '*', shape: {}}]}",
                "scaffolding_id": dependencies["scaffolding_id"],
                "record_ids": [dependencies["record_id"]],
            },
        )
        authoring = self.authoring()
        tree = authoring.tree(installed.name)
        classes = authoring.classes(document)
        inventory = self.documents.read(Document.INVENTORY)
        inventory["roots"][0]["scope_keys"] = [language]
        return Project(
            self.api,
            self.documents,
            root,
            resolution,
            authoring,
            tree,
            classes,
            self.unit(authoring, tree, classes, self.scope(language)),
            inventory,
        )
