from copy import deepcopy
from http import HTTPStatus

import pytest

from ...fixtures import Factory, Project

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("owner", ("", " Example", "Example ", "\t", "Example\n"))
def test_invalid_nested_owner_cannot_be_published(project: Project, owner: str) -> None:
    unit = deepcopy(project.unit)
    unit["placements"][0]["source_owner"] = ["ExampleParent", owner]
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


def test_empty_key_among_valid_scope_keys_is_rejected(project: Project) -> None:
    body = deepcopy(project.publication_body([project.unit]))
    body["inventory"]["roots"][0]["scope_keys"].append("")
    project.api.post(project.publications_url(), body, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize(
    "version",
    (
        {},
        {"kind": "ExampleVersion"},
        {"kind": "UnknownSourceVersion", "value": "example"},
        {"kind": "KnownSourceVersion"},
    ),
)
def test_version_tag_must_match_its_payload(project: Project, factory: Factory, version: dict[str, str]) -> None:
    unit = deepcopy(project.unit)
    configuration = unit["correspondence"]
    configuration["scopes"][0]["language_version"] = version
    unit["correspondence"] = factory.configuration(
        configuration["model_revision"], configuration["scopes"], configuration["nominal_bindings"]
    )
    project.api.post(project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY)
    accepted = project.publish([project.unit])
    assert accepted["version"] == 1
    assert accepted["units"][0]["correspondence"] == project.unit["correspondence"]
