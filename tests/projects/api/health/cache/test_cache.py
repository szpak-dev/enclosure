from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client
from modwire.application import CacheOptions, ModwireApplication

from ...support import (
    ArchitectureContractFixture,
    accept_health_architecture,
    discover,
    python_project,
    registration,
)

pytestmark = [pytest.mark.django_db, pytest.mark.health]


class TestHealthCacheAttacks:
    @pytest.mark.health_serial
    @pytest.mark.django_db(transaction=True)
    @pytest.mark.parametrize("attack", ["corrupt_ownership", "missing_ownership", "unavailable"])
    def test_health_rejects_unusable_cache_and_recovers_after_restoration(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
        attack: str,
    ) -> None:
        python_project(tmp_path)
        resolution = client.post(
            "/api/projects",
            data=registration(discover(client, tmp_path), dependencies),
            content_type="application/json",
        ).json()
        accept_health_architecture(client, tmp_path, resolution)
        url = (
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )
        cache = Path(settings.MODWIRE_CACHE_DIRECTORY)
        baseline = client.get(url)
        assert baseline.status_code == 200, baseline.json()
        entries = tuple(entry for entry in cache.rglob("*") if entry.is_file())
        assert entries
        originals = {entry: entry.read_bytes() for entry in entries}
        backup = cache.with_name(cache.name + "-saved")
        try:
            if attack == "unavailable":
                cache.rename(backup)
                cache.write_text("unavailable")
            else:
                for entry in entries:
                    if attack == "corrupt_ownership":
                        entry.write_bytes(b"{")
                    else:
                        entry.unlink()
            rejected = client.get(url)
        finally:
            if attack == "unavailable":
                cache.unlink()
                backup.rename(cache)
            else:
                for entry, content in originals.items():
                    entry.parent.mkdir(parents=True, exist_ok=True)
                    entry.write_bytes(content)
        assert rejected.status_code == 422, rejected.json()
        assert rejected.json()["detail"].startswith("Project health cache could not be used:")
        recovered = client.get(url)
        assert recovered.status_code == 200, recovered.json()
        assert recovered.json() == baseline.json()

    @pytest.mark.health_serial
    def test_health_recomputes_after_its_cache_namespace_is_cleared(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        python_project(tmp_path)
        resolution = client.post(
            "/api/projects",
            data=registration(discover(client, tmp_path), dependencies),
            content_type="application/json",
        ).json()
        accept_health_architecture(client, tmp_path, resolution)
        url = (
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )
        baseline = client.get(url)
        assert baseline.status_code == 200, baseline.json()
        ModwireApplication.create().clear_cache(
            CacheOptions(
                directory=settings.MODWIRE_CACHE_DIRECTORY,
                namespace=resolution["workspace"]["id"],
                max_bytes=settings.MODWIRE_CACHE_MAX_BYTES,
            )
        )
        recovered = client.get(url)
        assert recovered.status_code == 200, recovered.json()
        assert recovered.json() == baseline.json()


class TestHealthCacheInvariants:
    def test_configuration_change_invalidates_health_but_preserves_source_comparison(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        python_project(tmp_path)
        payload = registration(discover(client, tmp_path), dependencies)
        resolution = client.post("/api/projects", data=payload, content_type="application/json").json()
        accept_health_architecture(client, tmp_path, resolution)
        url = (
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )
        cold = client.get(url)
        warm = client.get(url)
        updated = client.put(
            f"/api/projects/{resolution['project']['id']}",
            data={
                "title": resolution["project"]["title"],
                "stack": payload["discovery"]["stack"],
                "boundaries_yaml": payload["boundaries_yaml"],
                "shape_yaml": payload["shape_yaml"].replace("max_classes_per_file: 1", "max_classes_per_file: 0"),
                "scaffolding_id": payload["scaffolding_id"],
            },
            content_type="application/json",
        )
        changed = client.get(url)
        assert cold.status_code == warm.status_code == updated.status_code == changed.status_code == 200
        assert cold.json()["healthy"] is True
        assert warm.json() == cold.json()
        assert changed.json()["healthy"] is False
        assert changed.json()["comparison"] == cold.json()["comparison"]
        assert changed.json()["revision"] != cold.json()["revision"]
        assert any(item["rule"] == "max_classes_per_file" for item in changed.json()["failures"])

    def test_publication_changes_health_only_when_the_new_reference_is_accepted(
        self,
        client: Client,
        dependencies: dict[str, str],
        tmp_path: Path,
    ) -> None:
        python_project(tmp_path)
        resolution = client.post(
            "/api/projects",
            data=registration(discover(client, tmp_path), dependencies),
            content_type="application/json",
        ).json()
        accept_health_architecture(client, tmp_path, resolution)
        url = (
            f"/api/projects/{resolution['project']['id']}/workspaces/{resolution['workspace']['id']}/health-violations"
        )
        baseline = client.get(url)
        diagram_set = client.post(
            "/api/diagram-sets",
            data={"title": "Replacement architecture", "description": "Example contract."},
            content_type="application/json",
        )
        assert diagram_set.status_code == 201, diagram_set.json()
        fixture = ArchitectureContractFixture(client, resolution["project"]["id"], diagram_set.json()["id"])
        publication = fixture.publish_example_architecture(value_type={"name": "Integer"})
        unpublished = client.get(url)
        fixture.accept_publication(publication)
        changed = client.get(url)
        assert baseline.status_code == unpublished.status_code == changed.status_code == 200
        assert unpublished.json() == baseline.json()
        assert baseline.json()["healthy"] is True
        assert changed.json()["healthy"] is False
        assert changed.json()["comparison"]["conclusion"] == "does_not_conform"
        assert (
            changed.json()["comparison"]["inputs"]["manifest_digest"]
            != baseline.json()["comparison"]["inputs"]["manifest_digest"]
        )
        assert changed.json()["comparison"]["inputs"]["captures"] == baseline.json()["comparison"]["inputs"]["captures"]
