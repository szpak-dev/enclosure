from copy import deepcopy

import pytest

from ...fixtures import Document, HttpWrite, Project, concurrent_posts, concurrent_requests

pytestmark = pytest.mark.django_db(transaction=True)


def test_concurrent_editors_cannot_both_commit_the_same_expected_revision(fresh_project: Project) -> None:
    diagram = fresh_project.classes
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
    assert fresh_project.authoring.diagram(diagram["id"]) == winner


def test_concurrent_publications_receive_distinct_monotonic_versions(fresh_project: Project) -> None:
    responses = concurrent_posts(
        fresh_project.publications_url(),
        (
            fresh_project.publication_body([fresh_project.unit]),
            fresh_project.publication_body([{**fresh_project.unit, "key": "example-second"}]),
        ),
    )
    assert all(response.status_code == 201 for response in responses), [
        response.content.decode() for response in responses
    ]
    publications = [response.json() for response in responses]
    assert {item["version"] for item in publications} == {1, 2}
    assert len({item["id"] for item in publications}) == 2
    assert len({item["revision"] for item in publications}) == 2
    for publication in publications:
        assert fresh_project.api.get(f"{fresh_project.publications_url()}/{publication['id']}") == publication


def test_concurrent_duplicate_publications_commit_only_once(fresh_project: Project) -> None:
    responses = concurrent_posts(
        fresh_project.publications_url(),
        (fresh_project.publication_body([fresh_project.unit]), fresh_project.publication_body([fresh_project.unit])),
    )
    assert sorted(response.status_code for response in responses) == [201, 422]
    published = next(response.json() for response in responses if response.status_code == 201)
    assert published["version"] == 1
    assert fresh_project.api.get(f"{fresh_project.publications_url()}/{published['id']}") == published
    assert fresh_project.publish([{**fresh_project.unit, "key": "example-second"}])["version"] == 2


def test_publication_racing_edit_archives_one_revision(fresh_project: Project) -> None:
    original = fresh_project.classes
    attributes = fresh_project.documents.read(Document.INTEGER_CLASS)["commands"][0]["arguments"]["attributes"]
    published, edited = concurrent_requests(
        (
            HttpWrite(fresh_project.publications_url(), fresh_project.publication_body([fresh_project.unit])),
            HttpWrite(
                f"/api/diagrams/{original['id']}/commands",
                {
                    "expected_revision": original["revision"],
                    "operation": "update_element",
                    "arguments": {"id": "example-service", "kind": "class", "changes": {"attributes": attributes}},
                },
            ),
        )
    )
    assert edited.status_code == 200, edited.content.decode()
    current = edited.json()
    assert current["revision"] == original["revision"] + 1
    assert fresh_project.authoring.diagram(original["id"]) == current
    assert published.status_code in (201, 422), published.content.decode()
    if published.status_code == 201:
        archived = published.json()
        diagram = next(item for item in archived["units"][0]["diagrams"] if item["diagram_id"] == original["id"])
        assert diagram["diagram_revision"] == original["revision"]
        assert diagram["snapshot"] == original["snapshot"]
        prop = next(
            item for item in fresh_project.manifest(archived)["units"][0]["assertions"] if item["kind"] == "property"
        )
        assert prop["type"]["reference"] == {"declaration": {"namespace": "uml.core", "key": "String"}, "arguments": []}
    updated = deepcopy(fresh_project.unit)
    updated["diagrams"][1]["expected_revision"] = current["revision"]
    accepted = fresh_project.publish([updated])
    assert accepted["version"] == (2 if published.status_code == 201 else 1)
    prop = next(
        item for item in fresh_project.manifest(accepted)["units"][0]["assertions"] if item["kind"] == "property"
    )
    assert prop["type"]["reference"] == {"declaration": {"namespace": "uml.core", "key": "Integer"}, "arguments": []}
