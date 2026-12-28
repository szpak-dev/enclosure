from pathlib import Path

import pytest

from ...choice_fixture import ChoiceDocuments
from ...fixtures import Conclusion, Document, Facet, Factory, Finding, Language, Source

pytestmark = [pytest.mark.django_db, pytest.mark.health]


@pytest.mark.parametrize("language", (Language.PYTHON, Language.TYPESCRIPT, Language.PHP))
def test_closed_choices_require_exact_evidence_at_each_position(
    factory: Factory, tmp_path: Path, language: Language
) -> None:
    project = Factory(factory.api, ChoiceDocuments()).project(tmp_path, language, Document.CHOICE_CLASS)
    publication = project.activate()
    facets = {Facet.PROPERTY_TYPE, Facet.PARAMETER_TYPE, Facet.RESULT_TYPE}
    for source in (Source.BASELINE, Source.CHOICE_EXTRA):
        project.source(source, language)
        mismatch = project.report()["comparison"]
        assert mismatch["conclusion"] == Conclusion.DOES_NOT_CONFORM, mismatch["findings"]
        assert mismatch["failed_count"] == 3
        assert {f["coordinate"]["facet"] for f in mismatch["findings"]} == facets
        assert all(f["kind"] == Finding.MISMATCHED and f["differences"] for f in mismatch["findings"])

    project.source(Source.CHOICE_UNKNOWN, language)
    unknown = project.report()["comparison"]
    assert unknown["conclusion"] == Conclusion.UNVERIFIED, unknown["findings"]
    assert unknown["failed_count"] == 0
    assert {f["coordinate"]["facet"] for f in unknown["findings"]} == facets | {Facet.RESULT}
    assert all(f["kind"] == Finding.UNVERIFIED and f["reason"] and f["detail"] for f in unknown["findings"])

    project.source(Source.CHOICE_EXACT, language)
    exact = project.report()["comparison"]
    assert exact["conclusion"] == Conclusion.CONFORMS, exact["findings"]
    assert not exact["scope"]["omitted_assertions"]
    typed = [r for r in exact["receipts"] if r["coordinate"]["facet"] in facets]
    assert {r["coordinate"]["facet"] for r in typed} == facets
    assert all(r["status"] == "verified" and r["provenance"]["source_evidence"] for r in typed)
    assert project.manifest(publication)["publication_revision"] == publication["revision"]
