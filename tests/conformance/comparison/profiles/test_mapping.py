from copy import deepcopy
from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_repeated_class_views_check_their_own_members(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.PROPERTY_CLASS)
    operation = project.authoring.classes(Document.OPERATION_CLASS)
    unit = deepcopy(project.unit)
    unit["diagrams"].append(
        {"diagram_id": operation["id"], "expected_revision": operation["revision"], "kind": "classDiagram"}
    )
    unit["placements"].append({**unit["placements"][0], "class_diagram_id": operation["id"]})
    unit["authoring"] = project.authoring.context()
    project.accept(project.publish([unit]))
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
    project.source(Source.MISSING_METHOD)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    missing = [item for item in comparison["findings"] if item["kind"] == Finding.MISSING]
    assert len(missing) == 1
    assert missing[0]["coordinate"]["facet"] == Facet.OPERATION
    assert missing[0]["assertion_reference"]["owner"]["diagram_id"] == operation["id"]
    receipts = [item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.DECLARATION]
    assert len(receipts) == 2
    assert receipts[0]["coordinate"] == receipts[1]["coordinate"]
    assert receipts[0]["assertion_reference"] != receipts[1]["assertion_reference"]
    assert {item["assertion_reference"]["diagram_id"] for item in receipts} == {project.classes["id"], operation["id"]}


def test_distinct_classes_can_share_one_file(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.TWO_CLASSES, source=Source.SAME_FILE)
    unit = deepcopy(project.unit)
    unit["placements"].append({**unit["placements"][0], "class_element_id": "example-record"})
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS
    assert {
        tuple(item["coordinate"]["owners"])
        for item in comparison["receipts"]
        if item["coordinate"]["facet"] == Facet.DECLARATION
    } == {("ExampleService",), ("ExampleRecord",)}


def test_parameter_reordering_is_not_type_equivalence(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.TWO_PARAMETERS_CLASS, source=Source.TWO_PARAMETERS)
    project.activate()
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
    project.source(Source.REORDERED_PARAMETERS)
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert any(item["coordinate"]["facet"] == Facet.PARAMETERS for item in comparison["findings"])


def test_mixed_language_units_do_not_share_projected_facts(project: Project, factory: Factory) -> None:
    project.source(Source.BASELINE, Language.TYPESCRIPT)
    tree = project.authoring.tree("service.ts")
    classes = project.authoring.classes()
    second = factory.unit(project.authoring, tree, classes, factory.scope(Language.TYPESCRIPT))
    second["key"] = "example-typescript"
    first = deepcopy(project.unit)
    first["authoring"] = project.authoring.context()
    project.inventory["roots"][0]["scope_keys"].append(Language.TYPESCRIPT)
    project.accept(project.publish([first, second]))
    baseline = project.report()["comparison"]
    assert baseline["conclusion"] == Conclusion.CONFORMS
    assert {item["scope_key"] for item in baseline["inputs"]["captures"]} == {Language.PYTHON, Language.TYPESCRIPT}
    project.source(Source.PROPERTY_INTEGER, Language.TYPESCRIPT)
    changed = project.report()["comparison"]
    assert changed["failed_count"] == 1
    assert changed["findings"][0]["coordinate"]["scope"]["scope_key"] == Language.TYPESCRIPT
    assert changed["findings"][0]["coordinate"]["path"] == "src/example/service.ts"


def test_nested_owner_ignores_top_level_decoy(project: Project) -> None:
    project.source(Source.NESTED_OWNER)
    unit = deepcopy(project.unit)
    unit["placements"][0]["source_owner"] = ["ExampleOuter"]
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison
    assert comparison["findings"] == []
    assert all(
        item["coordinate"]["owners"] == ["ExampleOuter", "ExampleService"]
        for item in comparison["receipts"]
        if item["coordinate"]["facet"] != Facet.FILE
    )
