from copy import deepcopy
from pathlib import Path

import pytest

from ..fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Project, Source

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


@pytest.mark.parametrize("reverse", (False, True))
def test_configuration_isolation(factory: Factory, tmp_path: Path, reverse: bool) -> None:
    project = factory.project(tmp_path, document=Document.TOKEN_CLASS, source=Source.TOKEN)
    scope = project.unit["correspondence"]["scopes"][0]
    binding = {
        "id": "example-token",
        "universal_identity": {"namespace": "example", "key": "ExampleToken"},
        "source": {
            "scope_key": scope["key"],
            "path": "src/example/service.py",
            "owners": ["ExampleService"],
            "name": "ExampleToken",
        },
        "profile": scope["profile"],
    }
    tree = project.authoring.tree("service.py")
    classes = project.authoring.classes(Document.TOKEN_CLASS)
    mapped = factory.unit(project.authoring, tree, classes, scope)
    mapped["key"] = "example-mapped"
    mapped["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    unmapped = {**project.unit, "authoring": project.authoring.context()}
    project.accept(project.publish([mapped, unmapped] if reverse else [unmapped, mapped]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison
    type_receipts = [item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.PROPERTY_TYPE]
    assert len(type_receipts) == 2
    by_unit = {item["assertion_reference"]["owner"]["unit_key"]: item for item in type_receipts}
    assert by_unit["example-mapped"]["status"] == "verified"
    assert by_unit["example-mapped"]["provenance"]["nominal_binding_ids"] == ["example-token"]
    assert by_unit["example"]["status"] == "unverified"
    assert by_unit["example"]["provenance"]["nominal_binding_ids"] == []
    assert all(item["assertion_reference"]["owner"]["unit_key"] == "example" for item in comparison["findings"])


@pytest.mark.parametrize(
    "field,value",
    (
        ("path", "src/example/other.py"),
        ("owners", ["ExampleOther"]),
    ),
)
def test_nominal_mapping_requires_exact_location(
    factory: Factory, tmp_path: Path, field: str, value: str | list[str]
) -> None:
    project = factory.project(tmp_path, document=Document.TOKEN_CLASS, source=Source.TOKEN)
    scope = project.unit["correspondence"]["scopes"][0]
    source = {
        "scope_key": scope["key"],
        "path": "src/example/service.py",
        "owners": ["ExampleService"],
        "name": "ExampleToken",
    }
    source[field] = value
    binding = {
        "id": "example-token",
        "universal_identity": {"namespace": "example", "key": "ExampleToken"},
        "source": source,
        "profile": scope["profile"],
    }
    unit = deepcopy(project.unit)
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert any(item["reason"] == "no_applicable_rule" for item in comparison["findings"])


@pytest.mark.parametrize(
    "field,value",
    (("profile_id", "example-unsupported"), ("digest", "example-altered"), ("version", "3")),
)
def test_unknown_profile_is_unverified(project: Project, factory: Factory, field: str, value: str) -> None:
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    scope["profile"][field] = value
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert any(item["reason"] == "unsupported_profile" for item in comparison["findings"])
    assert comparison["failed_count"] == 0


def test_competing_rules_are_unverified(project: Project, factory: Factory) -> None:
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    binding = {
        "id": "example-competing-rule",
        "universal_identity": {"namespace": "example", "key": "ExampleToken"},
        "source": {
            "scope_key": scope["key"],
            "path": "src/example/service.py",
            "owners": ["ExampleService"],
            "name": "str",
        },
        "profile": scope["profile"],
    }
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison
    assert comparison["failed_count"] == 0
    assert comparison["findings"]
    assert all(item["reason"] == "ambiguous_rules" for item in comparison["findings"])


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


@pytest.mark.parametrize("reverse", (False, True))
def test_conflicting_nominal_maps_stay_unit_scoped(factory: Factory, tmp_path: Path, reverse: bool) -> None:
    project = factory.project(tmp_path, document=Document.TOKEN_CLASS, source=Source.TOKEN)
    second = factory.unit(
        project.authoring,
        project.authoring.tree("service.py"),
        project.authoring.classes(Document.OTHER_TOKEN_CLASS),
        factory.scope(Language.PYTHON),
    )
    second["key"] = "example-other"
    first = {**project.unit, "authoring": project.authoring.context()}
    units = [first, second]
    for unit, name in zip(units, ("ExampleToken", "ExampleOther"), strict=True):
        scope = unit["correspondence"]["scopes"][0]
        unit["correspondence"] = factory.configuration(
            project.authoring.model["revision"],
            [scope],
            [
                {
                    "id": unit["key"],
                    "universal_identity": {"namespace": "example", "key": name},
                    "source": {
                        "scope_key": scope["key"],
                        "path": "src/example/service.py",
                        "owners": ["ExampleService"],
                        "name": "ExampleToken",
                    },
                    "profile": scope["profile"],
                }
            ],
        )
    project.accept(project.publish(list(reversed(units)) if reverse else units))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison
    receipts = [item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.PROPERTY_TYPE]
    assert len(receipts) == 2
    for receipt in receipts:
        key = receipt["assertion_reference"]["owner"]["unit_key"]
        assert receipt["status"] == "verified"
        assert receipt["provenance"]["nominal_binding_ids"] == [key]
