from pathlib import Path

import pytest

from ..fixtures import Conclusion, Document, Facet, Factory, Finding, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_member_restrictions_require_one_proven_and_bound_enum_owner(factory: Factory, tmp_path: Path) -> None:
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
    for source, reason in (
        (Source.ENUM_EXTERNAL, "unresolved_nominal_identity"),
        (Source.ENUM_MIXED, "rule_precondition_unproven"),
        (Source.ENUM_PARTIAL, "unsupported_source_form"),
    ):
        project.source(source)
        comparison = project.report()["comparison"]
        assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
        assert comparison["failed_count"] == 0
        (finding,) = comparison["findings"]
        assert finding["coordinate"]["facet"] == Facet.PROPERTY_TYPE
        assert finding["kind"] == Finding.UNVERIFIED
        assert finding["reason"] == reason and finding["detail"] and finding["observations"]

    project.source(Source.BASELINE)
    wrong = project.report()["comparison"]
    assert wrong["conclusion"] == Conclusion.DOES_NOT_CONFORM
    (failure,) = wrong["findings"]
    assert failure["coordinate"]["facet"] == Facet.PROPERTY_TYPE and failure["kind"] == Finding.MISMATCHED

    for source in (Source.ENUM_RESTRICTION, Source.ENUM_LOCAL):
        project.source(source)
        result = project.report()["comparison"]
        assert result["conclusion"] == Conclusion.CONFORMS, result["findings"]
        (receipt,) = [r for r in result["receipts"] if r["coordinate"]["facet"] == Facet.PROPERTY_TYPE]
        assert receipt["status"] == "verified"
        assert receipt["provenance"]["nominal_binding_ids"] == [binding["id"]]
        assert receipt["provenance"]["source_evidence"]
