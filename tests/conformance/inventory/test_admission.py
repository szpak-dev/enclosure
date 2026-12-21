from copy import deepcopy
from http import HTTPStatus

import pytest
from pydantic import JsonValue

from ..fixtures import Project

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("field", ("coverage", "file_scan_policy", "exclusions"))
def test_unit_cannot_override_publication_policy(project: Project, field: str) -> None:
    unit = {**project.unit, field: project.inventory[field]}
    response = project.api.post(
        project.publications_url(), project.publication_body([unit]), HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert field in str(response["detail"])
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize(
    "field", ("inventory", "coverage", "roots", "file_scan_policy", "exclusions", "excluded_directories", "file_only")
)
def test_omitted_policy_is_never_inferred(project: Project, field: str) -> None:
    body = deepcopy(project.publication_body([project.unit]))
    target = body if field == "inventory" else body["inventory"]
    del target[field]
    response = project.api.post(project.publications_url(), body, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert field in str(response["detail"])
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize(
    "key,path,diagnostic",
    (
        ("package", "src/other", "unique"),
        ("second", "src/example", "overlap"),
        ("second", "src/example/sub", "overlap"),
        ("second", "src", "overlap"),
        ("second", ".", "overlap"),
    ),
)
def test_conflicting_last_root_consumes_no_version(project: Project, key: str, path: str, diagnostic: str) -> None:
    inventory = deepcopy(project.inventory)
    inventory["roots"].append({"key": key, "source_root": path, "scope_keys": ["python"]})
    response = project.api.post(
        project.publications_url(), {"inventory": inventory, "units": [project.unit]}, HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert diagnostic in response["detail"]
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize(
    "changes,diagnostic",
    (
        ({"roots": []}, "roots"),
        ({"file_scan_policy": {"excluded_patterns": ["*.tmp"], "follow_symlinks": False}}, "unfiltered"),
        ({"roots": [{"key": "package", "source_root": "src/example", "scope_keys": []}]}, "scope_keys"),
        ({"roots": [{"key": "package", "source_root": "src/example", "scope_keys": ["missing"]}]}, "language scopes"),
        (
            {"roots": [{"key": "package", "source_root": "src/example", "scope_keys": ["python", "extra"]}]},
            "language scopes",
        ),
        (
            {"roots": [{"key": "package", "source_root": "src/example-old", "scope_keys": ["python"]}]},
            "exact inventory root",
        ),
        ({"exclusions": [{"path": "src/example", "reason": "All"}]}, "entire inventory root"),
        ({"exclusions": [{"path": "src/example-old", "reason": "Outside"}]}, "outside"),
        (
            {
                "exclusions": [
                    {"path": "src/example/out", "reason": "Output"},
                    {"path": "src/example/out/tmp", "reason": "Nested"},
                ]
            },
            "disjoint",
        ),
        ({"excluded_directories": [{"name": "example", "reason": "Hide package"}]}, "cannot be excluded"),
        (
            {"excluded_directories": [{"name": "build", "reason": "First"}, {"name": "build", "reason": "Second"}]},
            "unique",
        ),
        ({"file_only": [{"path": "src/example/service.py", "reason": "Hide class"}]}, "file-only asset"),
        ({"file_only": [{"path": "src/other/page.html", "reason": "Outside"}]}, "outside"),
        ({"file_only": [{"path": "src/example", "reason": "Directory"}]}, "governed file"),
        (
            {
                "file_only": [
                    {"path": "src/example/page.html", "reason": "First"},
                    {"path": "src/example/page.html", "reason": "Second"},
                ]
            },
            "unique",
        ),
        (
            {
                "file_only": [{"path": "src/example/build/page.html", "reason": "Asset"}],
                "excluded_directories": [{"name": "build", "reason": "Output"}],
            },
            "governed file",
        ),
        (
            {
                "file_only": [{"path": "src/example/page.html", "reason": "Asset"}],
                "exclusions": [{"path": "src/example/page.html", "reason": "Excluded"}],
            },
            "governed file",
        ),
    ),
)
def test_policy_conflicts_reject_the_whole_publication(
    project: Project, changes: dict[str, JsonValue], diagnostic: str
) -> None:
    accepted = project.publish([project.unit])
    before = project.manifest(accepted)
    project.inventory["coverage"] = "closed"
    body = {"inventory": {**project.inventory, **changes}, "units": [project.unit]}
    response = project.api.post(project.publications_url(), body, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert diagnostic in str(response["detail"])
    assert project.manifest(accepted) == before
    replacement = project.publish([project.unit])
    assert replacement["version"] == accepted["version"] + 1
    assert replacement["inventory"] == project.inventory
    assert project.manifest(replacement)["inventory"] == project.inventory


@pytest.mark.parametrize("name", ("", ".", "..", "a/b", "a\\b", "a\x00b"))
def test_directory_exclusion_requires_one_literal_segment(project: Project, name: str) -> None:
    body = deepcopy(project.publication_body([project.unit]))
    body["inventory"]["excluded_directories"] = [{"name": name, "reason": "Output"}]
    project.api.post(project.publications_url(), body, HTTPStatus.UNPROCESSABLE_ENTITY)
    assert project.publish([project.unit])["version"] == 1


@pytest.mark.parametrize(
    "field,rule",
    (
        ("exclusions", {"path": "src/example/build"}),
        ("excluded_directories", {"name": "build"}),
        ("file_only", {"path": "src/example/example.html"}),
    ),
)
def test_coverage_exceptions_require_a_reason(project: Project, field: str, rule: dict[str, str]) -> None:
    body = deepcopy(project.publication_body([project.unit]))
    for reason in ("", " ", " unreviewed"):
        body["inventory"][field] = [{**rule, "reason": reason}]
        response = project.api.post(project.publications_url(), body, HTTPStatus.UNPROCESSABLE_ENTITY)
        assert "reason" in str(response["detail"])
    project.inventory[field] = [{**rule, "reason": "Reviewed example."}]
    accepted = project.publish([project.unit])
    assert accepted["version"] == 1
    assert project.manifest(accepted)["inventory"] == project.inventory
