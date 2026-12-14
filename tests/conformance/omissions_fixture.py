from copy import deepcopy
from dataclasses import dataclass

from pydantic import JsonValue

from .fixtures import Project


@dataclass(frozen=True)
class OmissionsFixture:
    project: Project

    def unit(self, reason: str) -> dict[str, JsonValue]:
        unit = deepcopy(self.project.unit)
        second = self.project.authoring.classes()
        unit["diagrams"].append(
            {"diagram_id": second["id"], "expected_revision": second["revision"], "kind": "classDiagram"}
        )
        unit["placements"].append({**unit["placements"][0], "class_diagram_id": second["id"]})
        unit["authoring"] = self.project.authoring.context()
        unit["omitted_facets"] = [
            {
                "coordinate": {
                    "diagram_id": diagram["id"],
                    "diagram_revision": diagram["revision"],
                    "class_element_id": "example-service",
                    "member": member,
                    "facet": facet,
                },
                "reason": reason,
            }
            for diagram in (self.project.classes, second)
            for member, facet in (
                ({"kind": "property", "name": "value"}, "type"),
                ({"kind": "parameter", "operation_position": 0, "position": 0, "name": "request"}, "type"),
                ({"kind": "operation", "position": 0, "name": "execute"}, "result"),
            )
        ]
        return unit
