import pytest

from ..fixtures import Project, concurrent_posts

pytestmark = pytest.mark.django_db(transaction=True)


def test_concurrent_editors_cannot_both_commit_the_same_expected_revision(project: Project) -> None:
    diagram = project.classes
    commands = tuple(
        {
            "expected_revision": diagram["revision"],
            "operation": "update_element",
            "arguments": {"id": "example-service", "kind": "class", "changes": {"comment": comment}},
        }
        for comment in ("Example first edit.", "Example second edit.")
    )
    responses = concurrent_posts(f"/api/diagrams/{diagram['id']}/commands", commands)
    assert sorted(response.status_code for response in responses) == [200, 422]
    winner = next(response.json() for response in responses if response.status_code == 200)
    assert winner["revision"] == diagram["revision"] + 1
    assert project.authoring.diagram(diagram["id"]) == winner


def test_concurrent_publications_receive_distinct_monotonic_versions(project: Project) -> None:
    responses = concurrent_posts(
        project.publications_url(),
        ({"units": [project.unit]}, {"units": [{**project.unit, "key": "example-second"}]}),
    )
    assert all(response.status_code == 201 for response in responses), [
        response.content.decode() for response in responses
    ]
    publications = [response.json() for response in responses]
    assert {item["version"] for item in publications} == {1, 2}
    assert len({item["id"] for item in publications}) == 2
    assert len({item["revision"] for item in publications}) == 2
    for publication in publications:
        assert project.api.get(f"{project.publications_url()}/{publication['id']}") == publication


def test_concurrent_duplicate_publications_commit_only_once(project: Project) -> None:
    responses = concurrent_posts(project.publications_url(), ({"units": [project.unit]}, {"units": [project.unit]}))
    assert sorted(response.status_code for response in responses) == [201, 422]
    published = next(response.json() for response in responses if response.status_code == 201)
    assert published["version"] == 1
    assert project.api.get(f"{project.publications_url()}/{published['id']}") == published
    assert project.publish([{**project.unit, "key": "example-second"}])["version"] == 2
