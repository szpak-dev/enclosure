from pathlib import Path

import pytest

from ...fixtures import Conclusion, Document, Documents, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


def test_inline_choices_preserve_generic_arguments_through_publication(factory: Factory, tmp_path: Path) -> None:
    project = Factory(factory.api, Documents(vocabulary="v2")).project(
        tmp_path, Language.PYTHON, Document.GENERIC_CHOICE_CLASS, Source.GENERIC_CHOICE_WRONG
    )
    project.activate()
    facets = {Facet.PROPERTY_TYPE, Facet.PARAMETER_TYPE, Facet.RESULT_TYPE}
    wrong = project.report()["comparison"]
    assert wrong["conclusion"] == Conclusion.DOES_NOT_CONFORM, wrong["findings"]
    assert wrong["failed_count"] == 3
    assert {f["coordinate"]["facet"] for f in wrong["findings"]} == facets
    assert all(f["kind"] == Finding.MISMATCHED and f["differences"] for f in wrong["findings"])

    project.source(Source.GENERIC_CHOICE_EXACT, Language.PYTHON)
    exact = project.report()["comparison"]
    assert exact["conclusion"] == Conclusion.CONFORMS, exact["findings"]
    typed = [r for r in exact["receipts"] if r["coordinate"]["facet"] in facets]
    assert {r["coordinate"]["facet"] for r in typed} == facets
    assert all(r["status"] == "verified" and r["provenance"]["source_evidence"] for r in typed)
