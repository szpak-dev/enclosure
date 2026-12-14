from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urlencode

from pydantic import JsonValue

from .fixtures import Project


class Collection(StrEnum):
    FINDINGS = "findings"
    RECEIPTS = "receipts"
    EVIDENCE = "evidence"
    OMISSIONS = "omissions"
    FAILURES = "failures"
    ADVISORIES = "advisories"


class FindingKind(StrEnum):
    FAILURE = "failure"
    ADVISORY = "advisory"


@dataclass(frozen=True)
class ArtifactPages:
    project: Project
    revision: str

    def url(self, collection: Collection, offset: int = 0, limit: int = 1) -> str:
        base = self.project.health_url().removesuffix("health-violations")
        query = {"expected_revision": self.revision, "offset": offset, "limit": limit}
        if collection in (Collection.FAILURES, Collection.ADVISORIES):
            query["kind"] = FindingKind.FAILURE if collection == Collection.FAILURES else FindingKind.ADVISORY
            path = base + "health-findings"
        else:
            path = base + f"architecture-health-{collection}"
        return path + "?" + urlencode(query)

    def read(self, status: HTTPStatus = HTTPStatus.OK) -> dict[Collection, dict[str, JsonValue]]:
        return {collection: self.project.api.get(self.url(collection), status) for collection in Collection}


@contextmanager
def missing_directory(directory: Path) -> Iterator[None]:
    backup = directory.with_name(directory.name + "-paging-saved")
    directory.rename(backup)
    try:
        yield
    finally:
        backup.rename(directory)


@contextmanager
def unavailable_cache(directory: Path) -> Iterator[None]:
    with missing_directory(directory):
        directory.write_bytes(b"Example cache unavailable")
        try:
            yield
        finally:
            directory.unlink()
