import json
from dataclasses import dataclass
from pathlib import Path

from django.test import Client
from pydantic import JsonValue


@dataclass(frozen=True)
class ClassAuthoringFixture:
    client: Client

    def create(self, title: str, classes: dict[str, str]) -> dict[str, JsonValue]:
        model_body = json.loads((Path(__file__).parent / "fixtures" / "authoring-model.json").read_text())
        published = self.client.post("/api/diagrams/universal-models", data=model_body, content_type="application/json")
        assert published.status_code == 201, published.content.decode()
        model_revision = published.json()["revision"]
        group = self.client.post(
            "/api/diagram-sets",
            data={"title": title, "description": "Example class command fixture."},
            content_type="application/json",
        )
        assert group.status_code == 201
        group_id = group.json()["id"]
        created = self.client.post(
            f"/api/diagram-sets/{group_id}/diagrams",
            data={"title": title, "kind": "classDiagram"},
            content_type="application/json",
        )
        assert created.status_code == 201
        diagram = created.json()
        initialized = self.client.post(
            f"/api/diagram-sets/{group_id}/authoring-model",
            data={
                "model_revision": model_revision,
                "bindings": [
                    {
                        "diagram_id": diagram["id"],
                        "class_element_id": element_id,
                        "identity": {"namespace": "example", "key": name},
                    }
                    for element_id, name in classes.items()
                ],
            },
            content_type="application/json",
        )
        assert initialized.status_code == 201, initialized.content.decode()
        return diagram
