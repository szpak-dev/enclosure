from copy import deepcopy
from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize(
    "document,source",
    (
        (Document.SEQUENCE_CLASS, Source.REPEATED_TUPLE),
        (Document.SINGLE_PRODUCT_CLASS, Source.FIXED_TUPLE),
        (Document.EMPTY_PRODUCT_CLASS, Source.EMPTY_TUPLE),
        (Document.PRODUCT_CLASS, Source.PRODUCT),
    ),
)
def test_tuple_mode_maps_to_exact_universal_constructor(
    factory: Factory, tmp_path: Path, document: Document, source: Source
) -> None:
    project = factory.project(tmp_path, document=document, source=source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
    assert len(comparison["receipts"]) == 9
    assert all(r["status"] == "verified" for r in comparison["receipts"])
    project.source(Source.FIXED_TUPLE if source == Source.REPEATED_TUPLE else Source.REPEATED_TUPLE)
    changed = project.report()["comparison"]
    assert changed["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert len(changed["findings"]) == 1
    assert changed["findings"][0]["coordinate"]["facet"] == Facet.PROPERTY_TYPE
    expected = changed["findings"][0]["differences"][0]["expected"]["reference"]
    observed = changed["findings"][0]["differences"][0]["observed"]["reference"]
    assert expected["declaration"] != observed["declaration"]


def test_repeated_tuple_recurses_under_same_catalogue(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.NESTED_CLASS, source=Source.NESTED_REPEATED)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
    typed = next(r for r in comparison["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE)
    assert len(typed["provenance"]["profiles"]) == 1
    assert {rule["reference"]["target"]["key"] for rule in typed["provenance"]["rules"]} == {"Map", "String", "Integer"}


@pytest.mark.parametrize("source", (Source.REPEATED_UNKNOWN, Source.REPEATED_UNION))
def test_repeated_tuple_cannot_hide_unresolved_child(factory: Factory, tmp_path: Path, source: Source) -> None:
    project = factory.project(tmp_path, document=Document.SEQUENCE_CLASS, source=source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED
    assert comparison["failed_count"] == 0
    assert len(comparison["findings"]) == 1
    assert comparison["findings"][0]["reason"]
    assert comparison["findings"][0]["detail"]
    project.source(Source.REPEATED_TUPLE)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.parametrize("source", (Source.COMPUTED, Source.CACHED))
def test_typed_computed_property_is_not_an_ordinary_method(factory: Factory, tmp_path: Path, source: Source) -> None:
    project = factory.project(tmp_path, source=source)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
    project.source(Source.ORDINARY_METHOD)
    changed = project.report()["comparison"]
    assert changed["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert any(f["kind"] == Finding.MISSING and f["coordinate"]["facet"] == Facet.PROPERTY for f in changed["findings"])


@pytest.mark.parametrize("source", (Source.ENUM_STRING, Source.ENUM_INTEGER))
def test_enum_member_type_is_nominal_and_never_its_backing_scalar(
    factory: Factory, tmp_path: Path, source: Source
) -> None:
    project = factory.project(tmp_path, document=Document.ENUM_CLASS, source=source)
    unit = deepcopy(project.unit)
    scope = unit["correspondence"]["scopes"][0]
    binding = {
        "id": "example-enum",
        "universal_identity": {"namespace": "example", "key": "ExampleService"},
        "source": {
            "scope_key": scope["key"],
            "path": "src/example/service.py",
            "owners": ["ExampleService"],
            "name": "ExampleService",
        },
        "profile": scope["profile"],
    }
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
    typed = next(r for r in comparison["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE)
    assert typed["provenance"]["nominal_binding_ids"] == ["example-enum"]
    project.source(Source.BASELINE)
    ordinary = project.report()["comparison"]
    assert ordinary["conclusion"] == Conclusion.DOES_NOT_CONFORM
    assert ordinary["findings"][0]["differences"][0]["observed"]["reference"]["declaration"] == {
        "namespace": "uml.core",
        "key": "String",
    }
    project.source(source)
    project.accept(project.publish([project.unit]))
    unmapped = project.report()["comparison"]
    assert unmapped["conclusion"] == Conclusion.UNVERIFIED
    assert unmapped["findings"][0]["reason"] == "no_applicable_rule"
