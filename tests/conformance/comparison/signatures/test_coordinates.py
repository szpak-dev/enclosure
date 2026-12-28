from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Facet, Factory, Language, Project, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_every_declared_coordinate_has_one_receipt(project: Project) -> None:
    project.activate()
    comparison = project.report()["comparison"]
    expected = {
        Facet.FILE: {"kind": "DeclarationCoordinate"},
        Facet.DECLARATION: {"kind": "DeclarationCoordinate"},
        Facet.PROPERTY: {"kind": "NamedMemberCoordinate", "name": "value"},
        Facet.PROPERTY_TYPE: {"kind": "NamedMemberCoordinate", "name": "value"},
        Facet.OPERATION: {"kind": "NamedMemberCoordinate", "name": "execute"},
        Facet.PARAMETERS: {"kind": "NamedMemberCoordinate", "name": "execute"},
        Facet.PARAMETER_TYPE: {"kind": "ParameterCoordinate", "operation": "execute", "position": 0},
        Facet.RESULT: {"kind": "NamedMemberCoordinate", "name": "execute"},
        Facet.RESULT_TYPE: {"kind": "NamedMemberCoordinate", "name": "execute"},
    }
    assert len(comparison["receipts"]) == len(expected)
    assert {item["coordinate"]["facet"] for item in comparison["receipts"]} == set(expected)
    for receipt in comparison["receipts"]:
        coordinate = receipt["coordinate"]
        assert coordinate["member"] == expected[coordinate["facet"]]
        assert coordinate["path"] == "src/example/service.py"
        assert coordinate["owners"] == ([] if coordinate["facet"] == Facet.FILE else ["ExampleService"])
        assert receipt["status"] == "verified"


def test_second_parameter_type_has_its_own_coordinate(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, document=Document.POSITION_CLASS, source=Source.POSITION)
    project.activate()
    before = project.report()
    project.source(Source.POSITION_MISMATCH)
    comparison = project.report()["comparison"]
    assert comparison["failed_count"] == 1
    assert comparison["findings"][0]["coordinate"]["member"] == {
        "kind": "ParameterCoordinate",
        "operation": "execute",
        "position": 1,
    }
    parameters = [item for item in comparison["receipts"] if item["coordinate"]["facet"] == Facet.PARAMETER_TYPE]
    assert {item["coordinate"]["member"]["position"]: item["status"] for item in parameters} == {
        0: "verified",
        1: "mismatched",
    }
    project.source(Source.POSITION)
    assert project.report() == before


def test_destructured_parameter_is_not_dropped(factory: Factory, tmp_path: Path) -> None:
    project = factory.project(tmp_path, Language.TYPESCRIPT, source=Source.DESTRUCTURED)
    project.activate()
    comparison = project.report()["comparison"]
    assert comparison["conclusion"] == Conclusion.UNVERIFIED, comparison
    parameters = [
        item
        for item in comparison["receipts"]
        if item["coordinate"]["facet"] in (Facet.PARAMETERS, Facet.PARAMETER_TYPE)
    ]
    assert len(parameters) == 2
    assert all(item["status"] == "unverified" for item in parameters)
    project.source(Source.BASELINE, Language.TYPESCRIPT)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS


@pytest.mark.parametrize(
    "language,source,facets",
    (
        (
            Language.PYTHON,
            Source.OWNER_DECOY,
            (Facet.OPERATION, Facet.PARAMETERS, Facet.PARAMETER_TYPE, Facet.RESULT, Facet.RESULT_TYPE),
        ),
        (Language.JAVA, Source.AMBIGUOUS_PROPERTY, (Facet.PROPERTY, Facet.PROPERTY_TYPE)),
        (Language.PYTHON, Source.AMBIGUOUS_CLASS, tuple(facet for facet in Facet if facet != Facet.FILE)),
        (
            Language.JAVA,
            Source.OVERLOADED,
            (Facet.OPERATION, Facet.PARAMETERS, Facet.PARAMETER_TYPE, Facet.RESULT, Facet.RESULT_TYPE),
        ),
    ),
)
def test_unresolved_parent_cannot_verify_children(
    factory: Factory, tmp_path: Path, language: Language, source: Source, facets: tuple[Facet, ...]
) -> None:
    project = factory.project(tmp_path, language, source=source)
    project.activate()
    comparison = project.report()["comparison"]
    selected = [item for item in comparison["receipts"] if item["coordinate"]["facet"] in facets]
    assert len(selected) == len(facets)
    assert all(item["status"] != "verified" for item in selected), comparison
    assert comparison["findings"]
    project.source(Source.BASELINE, language)
    assert project.report()["comparison"]["conclusion"] == Conclusion.CONFORMS
