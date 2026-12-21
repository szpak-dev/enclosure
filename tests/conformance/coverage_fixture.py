from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile

from pydantic import JsonValue

from .fixtures import Document, Factory, Language, Project, Source


@dataclass(frozen=True)
class CoverageFixture:
    project: Project
    factory: Factory

    def closed(self) -> dict[str, JsonValue]:
        self.project.inventory["coverage"] = "closed"
        return deepcopy(self.project.unit)

    def overlapping(self, root: str) -> dict[str, JsonValue]:
        unit = self.closed()
        original = unit["correspondence"]["scopes"][0]
        overlap = {**original, "key": "example-overlap", "root": root}
        self.project.inventory["roots"][0]["scope_keys"].append(overlap["key"])
        unit["correspondence"] = self.factory.configuration(
            self.project.authoring.model["revision"], [original, overlap], []
        )
        return unit

    def add_root(self, key: str, root: str, language: Language) -> None:
        self.project.inventory["roots"].append({"key": key, "source_root": root, "scope_keys": [key]})
        configuration = self.project.unit["correspondence"]
        scope = {**self.factory.scope(language), "key": key, "root": root}
        self.project.unit["correspondence"] = self.factory.configuration(
            self.project.authoring.model["revision"],
            [*configuration["scopes"], scope],
            configuration["nominal_bindings"],
        )

    def extra(self, directory: str, language: Language = Language.PYTHON, variant: Source = Source.BASELINE) -> Path:
        source = self.project.documents.source(language, variant)
        folder = self.project.root / directory
        folder.mkdir(parents=True, exist_ok=True)
        return copyfile(source, folder / source.name.removesuffix(".fixture"))

    def sibling(self, document: Document, filename: str = "service.py") -> dict[str, JsonValue]:
        authoring = self.project.authoring
        unit = self.factory.unit(
            authoring, authoring.tree(filename), authoring.classes(document), self.factory.scope(Language.PYTHON)
        )
        unit["key"] = "sibling"
        self.project.unit["authoring"] = authoring.context()
        return unit
