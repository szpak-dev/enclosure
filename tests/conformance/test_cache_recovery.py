from pathlib import Path

import pytest
from django.conf import settings

from .fixtures import Project

pytestmark = [pytest.mark.django_db, pytest.mark.health, pytest.mark.health_serial]


@pytest.mark.parametrize("attack", ("corrupt", "missing", "unavailable"))
def test_cache_failure_is_reported_and_restoration_recovers_exact_health(project: Project, attack: str) -> None:
    project.activate()
    before = project.report()
    cache = Path(settings.MODWIRE_CACHE_DIRECTORY)
    files = tuple(path for path in cache.rglob("*") if path.is_file())
    assert files
    originals = {path: path.read_bytes() for path in files}
    backup = cache.with_name(cache.name + "-example-saved")
    try:
        if attack == "unavailable":
            cache.rename(backup)
            cache.write_bytes(b"example unavailable cache")
        else:
            for path in files:
                if attack == "corrupt":
                    path.write_bytes(b"{")
                else:
                    path.unlink()
        rejected = project.api.client.get(project.health_url())
    finally:
        if attack == "unavailable":
            cache.unlink()
            backup.rename(cache)
        else:
            for path, content in originals.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
    assert rejected.status_code == 422, rejected.content.decode()
    assert rejected.json()["detail"].startswith("Project health cache could not be used:")
    assert project.report() == before
