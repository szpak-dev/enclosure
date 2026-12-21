import json
import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, replace
from enum import StrEnum
from errno import ENXIO
from hashlib import sha256
from http import HTTPMethod, HTTPStatus
from pathlib import Path
from shutil import copyfile, rmtree
from threading import Barrier
from time import monotonic, sleep
from typing import Self

import httpx2
import pytest
from django.db import connections, transaction
from django.http import HttpResponse
from django.test import Client
from pydantic import JsonValue


class Language(StrEnum):
    PYTHON = "python"
    TYPESCRIPT = "typescript"
    PHP = "php"
    JAVA = "java"
    RUBY = "ruby"


class Conclusion(StrEnum):
    CONFORMS = "conforms"
    DOES_NOT_CONFORM = "does_not_conform"
    UNVERIFIED = "unverified"


class Finding(StrEnum):
    MISSING = "missing"
    MISMATCHED = "mismatched"
    UNEXPECTED = "unexpected"
    UNVERIFIED = "unverified"


class Facet(StrEnum):
    FILE = "file"
    DECLARATION = "declaration_name"
    PROPERTY = "property_name"
    PROPERTY_TYPE = "property_type"
    OPERATION = "operation_name"
    PARAMETERS = "parameters"
    PARAMETER_TYPE = "parameter_type"
    RESULT = "result"
    RESULT_TYPE = "result_type"


class Source(StrEnum):
    ANNOTATED = "annotated"
    ANNOTATED_QUALIFIED = "annotated_qualified"
    ANNOTATED_EXTENSIONS = "annotated_extensions"
    ANNOTATED_UNKNOWN = "annotated_unknown"
    ANNOTATED_UNION = "annotated_union"
    ANNOTATED_LITERAL = "annotated_literal"
    ANNOTATED_MISSING_METADATA = "annotated_missing_metadata"
    ANNOTATED_MISSING_TYPE = "annotated_missing_type"
    ANNOTATED_REPEATED = "annotated_repeated"
    ANNOTATED_NESTED = "annotated_nested"
    ANNOTATED_INTEGER = "annotated_integer"
    ANNOTATED_METADATA_CHANGE = "annotated_metadata_change"
    ENUM_RESTRICTION = "enum_restriction"
    ENUM_EXTERNAL = "enum_external"
    ENUM_MIXED = "enum_mixed"
    ENUM_PARTIAL = "enum_partial"
    ENUM_LOCAL = "enum_local"
    CHOICE_EXTRA = "choice_extra"
    CHOICE_UNKNOWN = "choice_unknown"
    CHOICE_EXACT = "choice_exact"
    BASELINE = "baseline"
    METHODS = "methods"
    METHOD_PARAMETER = "method_parameter"
    METHOD_RESULT = "method_result"
    RENAMED_CLASS = "renamed_class"
    RENAMED_METHOD = "renamed_method"
    PROPERTY_INTEGER = "property_integer"
    PARAMETER_INTEGER = "parameter_integer"
    RESULT_INTEGER = "result_integer"
    MISSING_CLASS = "missing_class"
    MISSING_PROPERTY = "missing_property"
    MISSING_METHOD = "missing_method"
    RENAMED_PARAMETER = "renamed_parameter"
    EXTRA_PARAMETER = "extra_parameter"
    NO_PARAMETERS = "no_parameters"
    ABSENT_ANNOTATION = "absent_annotation"
    UNION = "union"
    CALLABLE = "callable"
    LITERAL = "literal"
    NESTED = "nested"
    NESTED_OWNER = "nested_owner"
    SEQUENCE = "sequence"
    VOID = "void"
    VOID_ARGUMENTS = "void_arguments"
    TOKEN = "token"
    TWO_PARAMETERS = "two_parameters"
    REORDERED_PARAMETERS = "reordered_parameters"
    SAME_FILE = "same_file"
    AMBIGUOUS_CLASS = "ambiguous_class"
    AMBIGUOUS_METHOD = "ambiguous_method"
    EMPTY = "empty"
    MALFORMED = "malformed"
    SEMANTICS = "semantics"
    PARTIAL_PROPERTIES = "partial_properties"
    PARTIAL_PROPERTIES_KNOWN = "partial_properties_known"
    MISSING_RESULT_ANNOTATION = "missing_result_annotation"
    NESTED_UNKNOWN = "nested_unknown"
    NESTED_MISMATCH = "nested_mismatch"
    NESTED_UNION = "nested_union"
    WRONG_ARITY = "wrong_arity"
    POSITION = "position"
    POSITION_MISMATCH = "position_mismatch"
    POSITION_FIRST_MISMATCH = "position_first_mismatch"
    MIXED_OUTCOMES = "mixed_outcomes"
    DESTRUCTURED = "destructured"
    SET = "set"
    FROZENSET = "frozenset"
    FROZENSET_UNKNOWN = "frozenset_unknown"
    MAP = "map"
    MAPPING = "mapping"
    MAPPING_UNKNOWN = "mapping_unknown"
    MAPPING_REVERSED = "mapping_reversed"
    MAP_REVERSED = "map_reversed"
    PRODUCT = "product"
    PRODUCT_REVERSED = "product_reversed"
    REAL = "real"
    BOOLEAN = "boolean"
    BYTES = "bytes"
    BOXED = "boxed"
    SEQUENCE_SET = "sequence_set"
    OWNER_DECOY = "owner_decoy"
    AMBIGUOUS_PROPERTY = "ambiguous_property"
    OVERLOADED = "overloaded"
    MANY_PROPERTIES = "many_properties"
    MANY_MISMATCHES = "many_mismatches"
    REPEATED_TUPLE = "repeated_tuple"
    FIXED_TUPLE = "fixed_tuple"
    EMPTY_TUPLE = "empty_tuple"
    NESTED_REPEATED = "nested_repeated"
    REPEATED_UNKNOWN = "repeated_unknown"
    REPEATED_UNION = "repeated_union"
    COMPUTED = "computed"
    CACHED = "cached"
    ORDINARY_METHOD = "ordinary_method"
    ENUM_STRING = "enum_string"
    ENUM_INTEGER = "enum_integer"
    NOMINAL_INTEGER = "nominal_integer"


class Document(StrEnum):
    INVENTORY = "inventory"
    TYPE_EXPECTATIONS = "type-expectations"
    SOURCE_TYPES = "source-types"
    MODEL = "model"
    CHOICE_TYPES = "choice-types"
    CHOICE_CLASS = "choice-class"
    REDUCED_MODEL = "reduced-model"
    METHODS_CLASS = "methods-class"
    LARGE_MODEL = "large-model"
    CLASS = "class"
    NESTED_CLASS = "nested-class"
    SEQUENCE_CLASS = "sequence-class"
    VOID_CLASS = "void-class"
    TOKEN_CLASS = "token-class"
    OTHER_TOKEN_CLASS = "other-token-class"
    TWO_PARAMETERS_CLASS = "two-parameters-class"
    PROPERTY_CLASS = "property-class"
    OPERATION_CLASS = "operation-class"
    INTEGER_CLASS = "integer-class"
    TWO_CLASSES = "two-classes"
    POSITION_CLASS = "position-class"
    SET_CLASS = "set-class"
    MAP_CLASS = "map-class"
    MAP_REAL_CLASS = "map-real-class"
    PRODUCT_CLASS = "product-class"
    REAL_CLASS = "real-class"
    BOOLEAN_CLASS = "boolean-class"
    BYTES_CLASS = "bytes-class"
    MANY_PROPERTIES_CLASS = "many-properties-class"
    SINGLE_PRODUCT_CLASS = "single-product-class"
    EMPTY_PRODUCT_CLASS = "empty-product-class"
    ENUM_CLASS = "enum-class"
    TEMPLATE_TREE = "template-tree"
    SOURCE_TREE = "source-tree"


@dataclass(frozen=True)
class Documents:
    directory: Path = Path(__file__).parents[1] / "fixtures" / "conformance"

    def read(self, document: Document) -> dict[str, JsonValue]:
        return json.loads((self.directory / f"{document}.json").read_text(encoding="utf-8"))

    def attack(self, category: str, name: str) -> dict[str, JsonValue]:
        return json.loads((self.directory / "attacks" / category / f"{name}.json").read_text(encoding="utf-8"))

    def profile(self, language: Language) -> dict[str, JsonValue]:
        profiles = json.loads((self.directory / "profiles.json").read_text(encoding="utf-8"))
        return next(item for item in profiles if item["profile_id"] == language)

    def retired_profile(self, language: Language) -> dict[str, JsonValue]:
        profiles = json.loads((self.directory / "retired-profiles.json").read_text(encoding="utf-8"))
        return next(item for item in profiles if item["profile_id"] == language)

    def source(self, language: Language, variant: Source) -> Path:
        return next((self.directory.parent / "source" / "conformance" / language / variant).iterdir())

    def install(self, root: Path, language: Language, variant: Source) -> Path:
        source = self.source(language, variant)
        destination = root / "src" / "example" / source.name.removesuffix(".fixture")
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, destination)
        return destination


@dataclass(frozen=True)
class Api:
    client: Client

    def post(
        self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.CREATED
    ) -> dict[str, JsonValue]:
        response = self.client.post(url, data=body, content_type="application/json")
        assert response.status_code == status, response.content.decode()
        return response.json()

    def put(self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.put(url, data=body, content_type="application/json")
        assert response.status_code == status, response.content.decode()
        return response.json()

    def get(self, url: str, status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.get(url)
        assert response.status_code == status, response.content.decode()
        return response.json()


@dataclass(frozen=True)
class RemoteApi:
    client: httpx2.Client

    def post(
        self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.CREATED
    ) -> dict[str, JsonValue]:
        response = self.client.post(url, json=body)
        assert response.status_code == status, response.text
        return response.json()

    def put(self, url: str, body: dict[str, JsonValue], status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.put(url, json=body)
        assert response.status_code == status, response.text
        return response.json()

    def get(self, url: str, status: HTTPStatus = HTTPStatus.OK) -> dict[str, JsonValue]:
        response = self.client.get(url)
        assert response.status_code == status, response.text
        return response.json()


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


@dataclass(frozen=True)
class Project:
    api: Api | RemoteApi
    documents: Documents
    root: Path
    resolution: dict[str, JsonValue]
    authoring: Authoring
    tree: dict[str, JsonValue]
    classes: dict[str, JsonValue]
    unit: dict[str, JsonValue]
    inventory: dict[str, JsonValue]

    def bind(self, api: Api) -> Self:
        return replace(
            self,
            api=api,
            authoring=replace(self.authoring, api=api, model=deepcopy(self.authoring.model)),
            resolution=deepcopy(self.resolution),
            tree=deepcopy(self.tree),
            classes=deepcopy(self.classes),
            unit=deepcopy(self.unit),
            inventory=deepcopy(self.inventory),
        )

    @contextmanager
    def isolated(
        self, api: Api, source: Source = Source.BASELINE, language: Language = Language.PYTHON
    ) -> Iterator[Self]:
        instance = self.bind(api)
        instance.source(source, language)
        try:
            yield instance
        finally:
            rmtree(instance.root)

    def publications_url(self) -> str:
        return f"/api/projects/{self.resolution['project']['id']}/architecture-contract-publications"

    def publication_body(self, units: list[JsonValue]) -> dict[str, JsonValue]:
        return {"inventory": self.inventory, "units": units}

    def publish(self, units: list[JsonValue]) -> dict[str, JsonValue]:
        return self.api.post(self.publications_url(), self.publication_body(units))

    def accept(self, publication: dict[str, JsonValue]) -> None:
        binding = self.api.get(f"/api/projects/{self.resolution['project']['id']}/operating-contract-binding")
        self.api.post(
            f"/api/projects/operating-contracts/{binding['contract']['id']}/revisions",
            {
                "record_ids": [
                    item["id"] for item in binding["effective_revision"]["references"] if item["kind"] == "guidance"
                ],
                "references": [
                    {
                        "kind": "architecture",
                        "id": publication["id"],
                        "authority": publication["authority"],
                        "revision": publication["revision"],
                    }
                ],
            },
        )

    def activate(self) -> dict[str, JsonValue]:
        publication = self.publish([self.unit])
        self.accept(publication)
        return publication

    def health_url(self) -> str:
        project_id = self.resolution["project"]["id"]
        workspace_id = self.resolution["workspace"]["id"]
        return f"/api/projects/{project_id}/workspaces/{workspace_id}/health-violations"

    def report(self) -> dict[str, JsonValue]:
        return self.api.get(self.health_url())

    def manifest(self, publication: dict[str, JsonValue]) -> dict[str, JsonValue]:
        return self.api.get(f"{self.publications_url()}/{publication['id']}/manifest")

    def source(self, variant: Source, language: Language = Language.PYTHON) -> Path:
        return self.documents.install(self.root, language, variant)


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

    def configuration(self, revision: str, scopes: list[JsonValue], bindings: list[JsonValue]) -> dict[str, JsonValue]:
        content = {
            "model_revision": revision,
            "vocabulary_revision": "v1",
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
            "vocabulary_revision": "v1",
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
            "correspondence": self.configuration(authoring.model["revision"], [scope], []),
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


@dataclass(frozen=True)
class BlockedSource:
    path: Path

    def wait_for_reader(self) -> int:
        deadline = monotonic() + 10
        while monotonic() < deadline:
            try:
                return os.open(self.path, os.O_WRONLY | os.O_NONBLOCK)
            except OSError as error:
                if error.errno != ENXIO:
                    raise
                sleep(0.01)
        pytest.fail("The health request did not reach the blocking source fixture.")


def concurrent_posts(
    url: str, bodies: tuple[dict[str, JsonValue], ...], method: HTTPMethod = HTTPMethod.POST
) -> tuple[HttpResponse, ...]:
    return concurrent_requests(tuple(HttpWrite(url, body, method) for body in bodies))


@dataclass(frozen=True)
class HttpWrite:
    url: str
    body: dict[str, JsonValue]
    method: HTTPMethod = HTTPMethod.POST


def concurrent_requests(requests: tuple[HttpWrite, ...]) -> tuple[HttpResponse, ...]:
    start = Barrier(len(requests))

    def send(request: HttpWrite) -> HttpResponse:
        start.wait(timeout=10)
        try:
            return Client().generic(
                request.method, request.url, data=json.dumps(request.body), content_type="application/json"
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(requests)) as executor:
        return tuple(executor.map(send, requests))
