from copy import deepcopy
from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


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
