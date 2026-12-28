from copy import deepcopy
from http import HTTPStatus
from pathlib import Path

import pytest

from ...choice_fixture import ChoiceDocuments
from ...fixtures import Conclusion, Document, Facet, Factory, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_closed_alias_retains_its_binding_and_cannot_reuse_an_old_verdict(factory: Factory, tmp_path: Path) -> None:
    factory = Factory(factory.api, ChoiceDocuments())
    project = factory.project(tmp_path, document=Document.TOKEN_CLASS, source=Source.CLOSED_ALIAS)
    unit = deepcopy(project.unit)
    (scope,) = unit["correspondence"]["scopes"]
    binding = {
        "id": "example-binding",
        "universal_identity": {"namespace": "example", "key": "TextOrFlag"},
        "source": {
            "scope_key": scope["key"],
            "path": "src/example/service.py",
            "owners": ["ExampleService"],
            "name": "ExampleToken",
        },
        "profile": scope["profile"],
    }
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    previous = project.publish([unit])
    project.accept(previous)
    report = project.report()
    before = report["comparison"]
    assert before["conclusion"] == Conclusion.UNVERIFIED
    assert {item["coordinate"]["facet"] for item in before["findings"]} == {
        Facet.PROPERTY_TYPE,
        Facet.RESULT,
        Facet.RESULT_TYPE,
    }
    for item in before["findings"]:
        assert item["reason"] == "rule_precondition_unproven"
        assert item["provenance"]["nominal_binding_ids"] == ["example-binding"]
        (reference,) = item["provenance"]["source_evidence"]
        assert reference["coordinate"] == item["coordinate"]

    binding["universal_identity"]["key"] = "ExampleToken"
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [binding])
    project.accept(project.publish([unit]))
    url = project.health_url().removesuffix("health-violations") + "architecture-health-receipts"
    project.api.get(f"{url}?expected_revision={report['revision']}", HTTPStatus.UNPROCESSABLE_ENTITY)
    after = project.report()["comparison"]
    assert after["inputs"]["captures"] == before["inputs"]["captures"]
    assert after["inputs"]["configuration_digest"] != before["inputs"]["configuration_digest"]
    assert after["conclusion"] == Conclusion.DOES_NOT_CONFORM
    (finding,) = after["findings"]
    assert finding["coordinate"]["facet"] == Facet.RESULT_TYPE
    assert finding["differences"][0]["observed"]["reference"]["declaration"]["key"] == "ExampleToken"
    project.accept(previous)
    assert project.report()["comparison"] == before
