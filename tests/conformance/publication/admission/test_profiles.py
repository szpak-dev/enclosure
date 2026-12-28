from copy import deepcopy
from http import HTTPStatus

import pytest

from ...fixtures import Factory, Language, Project

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("field,value", (("profile_id", "example-unknown"), ("digest", "0" * 64), ("version", "999")))
def test_changed_profile_pin_is_rejected_before_publication(
    project: Project, factory: Factory, field: str, value: str
) -> None:
    unit = deepcopy(project.unit)
    (scope,) = unit["correspondence"]["scopes"]
    scope["profile"][field] = value
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    rejected = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert "exact correspondence profile revision" in rejected["detail"]
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize("project_language", tuple(Language), scope="module")
@pytest.mark.parametrize("retired", (True, False), ids=("retired", "wrong-language"))
def test_incompatible_profiles_cannot_consume_a_version(
    project: Project, factory: Factory, project_language: Language, retired: bool
) -> None:
    unit = deepcopy(project.unit)
    (scope,) = unit["correspondence"]["scopes"]
    foreign = Language.JAVA if project_language == Language.TYPESCRIPT else Language.TYPESCRIPT
    scope["profile"] = (
        factory.documents.retired_profile(project_language) if retired else factory.documents.profile(foreign)
    )
    unit["correspondence"] = factory.configuration(project.authoring.model["revision"], [scope], [])
    rejected = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert ("unavailable" if retired else "does not apply") in rejected["detail"]
    assert project.publish([project.unit])["version"] == 1
