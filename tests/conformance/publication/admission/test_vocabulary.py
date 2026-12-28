from copy import deepcopy
from http import HTTPStatus

import pytest

from ...fixtures import Factory, Project

pytestmark = pytest.mark.django_db


def test_valid_configuration_digest_cannot_change_the_model_vocabulary(project: Project, factory: Factory) -> None:
    unit = deepcopy(project.unit)
    unit["correspondence"] = factory.configuration(
        project.authoring.model["revision"], unit["correspondence"]["scopes"], [], "v2"
    )
    rejected = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert "vocabulary revisions differ" in rejected["detail"]
    assert project.publish([project.unit])["version"] == 1
