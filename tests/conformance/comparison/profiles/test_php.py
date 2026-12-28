from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Factory, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_integer_class_name_is_not_the_int_builtin(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.PHP, Document.INTEGER_CLASS, Source.NOMINAL_INTEGER)
    project.activate()
    comparison = project.report()["comparison"]
    available = next(item for item in comparison["inputs"]["runtime"]["profiles"] if item["profile_id"] == Language.PHP)
    assert available == factory.documents.profile(Language.PHP)
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison["findings"]
    assert comparison["failed_count"] == 0
    assert len(comparison["findings"]) == 1
    assert comparison["findings"][0]["reason"] == "no_applicable_rule"
    project.source(Source.PROPERTY_INTEGER, Language.PHP)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


def test_integer_class_uses_explicit_nominal_binding(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.PHP, Document.TOKEN_CLASS, Source.NOMINAL_INTEGER)
    unit = project.unit
    scope = unit["correspondence"]["scopes"][0]
    unit["correspondence"] = factory.configuration(
        project.authoring.model["revision"],
        [scope],
        [
            {
                "id": "example-integer-class",
                "universal_identity": {"namespace": "example", "key": "ExampleToken"},
                "source": {
                    "scope_key": scope["key"],
                    "path": "src/example/service.php",
                    "owners": ["ExampleService"],
                    "name": "integer",
                },
                "profile": scope["profile"],
            }
        ],
    )
    project.accept(project.publish([unit]))
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.CONFORMS, comparison["findings"]
    assert any(
        item["provenance"]["nominal_binding_ids"] == ["example-integer-class"] for item in comparison["receipts"]
    )
