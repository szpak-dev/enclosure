import json
from copy import deepcopy
from shutil import copyfile

import pytest

from ..fixtures import Facet, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_evidence_resolves_each_claim_to_its_source(project: Project) -> None:
    copyfile(project.documents.source(Language.PYTHON, Source.PROPERTY_INTEGER), project.root / "src/example/other.py")
    repeated = project.authoring.classes()
    other = project.authoring.classes()
    tree = project.authoring.tree("other.py")
    unit = deepcopy(project.unit)
    unit["diagrams"].extend(
        [
            {"diagram_id": repeated["id"], "expected_revision": repeated["revision"], "kind": "classDiagram"},
            {"diagram_id": other["id"], "expected_revision": other["revision"], "kind": "classDiagram"},
            {"diagram_id": tree["id"], "expected_revision": tree["revision"], "kind": "treeView-beta"},
        ]
    )
    unit["placements"].extend(
        [
            {**unit["placements"][0], "class_diagram_id": repeated["id"]},
            {**unit["placements"][0], "class_diagram_id": other["id"], "tree_diagram_id": tree["id"]},
        ]
    )
    unit["authoring"] = project.authoring.context()
    project.accept(project.publish([unit]))
    report = project.report()
    comparison = report["comparison"]
    assert comparison["failed_count"] == 1
    assert comparison["findings"][0]["coordinate"]["path"] == "src/example/other.py"
    url = project.health_url().removesuffix("health-violations") + "architecture-health-evidence"
    records = project.api.get(f"{url}?expected_revision={report['revision']}&limit=200")["items"]
    indexed = {json.dumps(item["reference"], sort_keys=True): item for item in records}
    assert len(indexed) == len(records)
    used = set()
    for claim in [*comparison["receipts"], *comparison["findings"]]:
        references = claim["provenance"]["source_evidence"]
        assert references
        for reference in references:
            key = json.dumps(reference, sort_keys=True)
            used.add(key)
            record = indexed[key]
            coordinate = reference["coordinate"]
            assert coordinate["path"] == claim["coordinate"]["path"]
            assert coordinate["owners"] == claim["coordinate"]["owners"]
            if coordinate["facet"] == Facet.FILE:
                assert record["producer_schema"] == "filesystem-entry-v1"
                assert record["payload"]["path"] == coordinate["path"] == reference["observation"]
                assert reference["capture_digest"] == comparison["inputs"]["filesystem_digest"]
            else:
                assert record["producer_schema"] == "modwire-source-fact-v14"
                assert record["payload"]["declaration_id"] == reference["observation"]
                assert reference["capture_digest"] in {
                    capture["digest"] for capture in comparison["inputs"]["captures"]
                }
                name = (
                    "ExampleService"
                    if coordinate["facet"] == Facet.DECLARATION
                    else "value"
                    if coordinate["facet"] in (Facet.PROPERTY, Facet.PROPERTY_TYPE)
                    else "execute"
                )
                assert record["payload"]["name"] == name
    assert used == set(indexed)
