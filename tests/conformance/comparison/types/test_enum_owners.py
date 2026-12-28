from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_member_bindings_cannot_silently_discard_literal_wrappers(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.TOKEN_CLASS, source=Source.ENUM_EXTERNAL)
    (scope,) = project.unit["correspondence"]["scopes"]
    binding = {
        "id": "example-state",
        "universal_identity": {"namespace": "example", "key": "ExampleToken"},
        "source": {
            "scope_key": scope["key"],
            "path": "src/example/service.py",
            "owners": ["ExampleService"],
            "name": "ExampleState",
        },
        "profile": scope["profile"],
    }
    configuration = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    project.accept(project.publish([{**project.unit, "correspondence": configuration}]))
    for source in (
        Source.ENUM_EXTERNAL,
        Source.ENUM_MIXED,
        Source.ENUM_PARTIAL,
        Source.ENUM_RESTRICTION,
        Source.ENUM_LOCAL,
    ):
        project.source(source)
        comparison = project.report()["comparison"]
        assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
        assert comparison["failed_count"] == 0
        assert comparison["findings"]
        for finding in comparison["findings"]:
            assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
            assert finding["kind"] == Finding.UNVERIFIED and finding["detail"] and finding["observations"]
        if source == Source.ENUM_EXTERNAL:
            assert {item["reason"] for item in comparison["findings"]} == {"unresolved_nominal_identity"}
        if source in (Source.ENUM_RESTRICTION, Source.ENUM_LOCAL):
            (item,) = comparison["findings"]
            assert item["reason"] == "no_applicable_rule"
            assert item["provenance"]["nominal_binding_ids"] == [binding["id"]]

    project.source(Source.BASELINE)
    wrong = project.report()["comparison"]
    assert wrong["conclusion"] == Conclusion.DOES_NOT_CONFORM
    (failure,) = wrong["findings"]
    assert failure["coordinate"]["facet"] == Facet.PROPERTY_TYPE and failure["kind"] == Finding.MISMATCHED
