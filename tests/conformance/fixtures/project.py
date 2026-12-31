from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, replace
from http import HTTPStatus
from pathlib import Path
from shutil import rmtree
from typing import Self

from pydantic import JsonValue

from .api import Api, RemoteApi
from .authoring import Authoring
from .documents import Documents, Language, Source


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
        self.accept_references(
            [
                {
                    "kind": "architecture",
                    "id": publication["id"],
                    "authority": publication["authority"],
                    "revision": publication["revision"],
                }
            ]
        )

    def accept_references(self, references: list[dict[str, JsonValue]]) -> None:
        binding = self.api.get(f"/api/projects/{self.resolution['project']['id']}/operating-contract-binding")
        contract = f"/api/projects/operating-contracts/{binding['contract']['id']}"
        payload = {
            "record_ids": [
                item["id"] for item in binding["effective_revision"]["references"] if item["kind"] == "guidance"
            ],
            "references": references,
        }
        preview = self.api.post(contract + "/revision-preview", payload, HTTPStatus.OK)
        receipt = preview["receipt"]
        if preview["requires_approval"]:
            self.api.approve(receipt)
        self.api.post(contract + "/revisions", {**payload, "receipt": receipt})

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
