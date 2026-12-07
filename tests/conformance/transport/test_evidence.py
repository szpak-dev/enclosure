import json
from copy import deepcopy
from pathlib import Path
from shutil import copyfile

import pytest

from ..fixtures import Document, Facet, Factory, Language, Project, Source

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
    source_types = project.documents.read(Document.SOURCE_TYPES)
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
            assert coordinate == claim["coordinate"]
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
                if coordinate["facet"] in (Facet.PROPERTY, Facet.PROPERTY_TYPE):
                    expected_type = {"src/example/service.py": "String", "src/example/other.py": "Integer"}[
                        coordinate["path"]
                    ]
                    assert record["payload"]["type"] == source_types[expected_type]
                elif coordinate["facet"] != Facet.DECLARATION:
                    assert len(record["payload"]["parameters"]) == 1
                    assert record["payload"]["parameters"][0]["binding"] == {"kind": "named", "name": "request"}
                    assert record["payload"]["parameters"][0]["type"] == source_types["String"]
                    assert record["payload"]["return_type"] == source_types["String"]
    assert used == set(indexed)


def test_method_payloads_preserve_types_and_positions(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.METHODS_CLASS, source=Source.METHODS)
    project.activate()
    original = project.report()
    source_types = project.documents.read(Document.SOURCE_TYPES)
    for variant, inspect_type in ((Source.METHODS, "Integer"), (Source.METHOD_PARAMETER, "String")):
        project.source(variant)
        report = project.report()
        url = project.health_url().removesuffix("health-violations") + "architecture-health-evidence"
        records = project.api.get(f"{url}?expected_revision={report['revision']}&limit=200")["items"]
        indexed = {json.dumps(item["reference"], sort_keys=True): item for item in records}
        claims = [
            item
            for item in report["comparison"]["receipts"]
            if item["coordinate"]["facet"] in (Facet.PARAMETER_TYPE, Facet.RESULT_TYPE)
        ]
        assert len(claims) == 4
        for claim in claims:
            position = claim["assertion_reference"]["position"]
            method, parameter, parameter_type, result_type = (
                ("execute", "request", "String", "String"),
                ("inspect", "item", inspect_type, "Boolean"),
            )[position]
            assert len(claim["provenance"]["source_evidence"]) == 1
            reference = claim["provenance"]["source_evidence"][0]
            assert reference["coordinate"] == claim["coordinate"]
            payload = indexed[json.dumps(reference, sort_keys=True)]["payload"]
            assert payload["name"] == method
            assert len(payload["parameters"]) == 1
            assert payload["parameters"][0]["binding"] == {"kind": "named", "name": parameter}
            assert payload["parameters"][0]["type"] == source_types[parameter_type]
            assert payload["return_type"] == source_types[result_type]
        assert report["comparison"]["failed_count"] == (0 if variant == Source.METHODS else 1)
    project.source(Source.METHODS)
    assert project.report() == original
