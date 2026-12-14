from copy import deepcopy
from dataclasses import dataclass

from pydantic import JsonValue

from .fixtures import Factory, Project


@dataclass(frozen=True)
class CoverageFixture:
    project: Project
    factory: Factory

    def closed(self) -> dict[str, JsonValue]:
        unit = deepcopy(self.project.unit)
        unit["coverage"] = "closed"
        return unit

    def overlapping(self, root: str) -> dict[str, JsonValue]:
        unit = self.closed()
        original = unit["correspondence"]["scopes"][0]
        overlap = {**original, "key": "example-overlap", "root": root}
        unit["correspondence"] = self.factory.configuration(
            self.project.authoring.model["revision"], [original, overlap], []
        )
        return unit
