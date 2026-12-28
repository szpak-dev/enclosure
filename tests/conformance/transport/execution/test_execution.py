import os
import socket
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, sleep
from urllib.parse import urlparse

import httpx2
import pytest
from django.http import HttpResponse
from django.test.utils import override_settings

from ...fixtures import BlockedSource, Documents, Factory, Project, RemoteApi


@pytest.mark.django_db(transaction=True)
@pytest.mark.health
@pytest.mark.health_serial
def test_timeout_releases_execution_capacity_and_recovers(fresh_project: Project) -> None:
    fresh_project.activate()
    before = fresh_project.report()
    blocking = fresh_project.root / "example-blocked.py"
    os.mkfifo(blocking)
    try:
        with override_settings(PROJECT_HEALTH_TIMEOUT_SECONDS=1):
            timed_out = fresh_project.api.client.get(fresh_project.health_url())
    finally:
        blocking.unlink()
    assert timed_out.status_code == 504
    assert timed_out.json() == {"detail": "Project health execution timed out."}
    assert fresh_project.report() == before


@pytest.mark.django_db(transaction=True)
@pytest.mark.health
@pytest.mark.health_serial
def test_timeout_releases_exhausted_capacity(
    fresh_project: Project, background_get: Callable[[str], HttpResponse]
) -> None:
    fresh_project.activate()
    before = fresh_project.report()
    blocking = fresh_project.root / "example-blocked.py"
    os.mkfifo(blocking)
    try:
        with override_settings(PROJECT_HEALTH_TIMEOUT_SECONDS=2), ThreadPoolExecutor(max_workers=1) as executor:
            active = executor.submit(background_get, fresh_project.health_url())
            writer = BlockedSource(blocking).wait_for_reader()
            try:
                unavailable = fresh_project.api.client.get(fresh_project.health_url())
                timed_out = active.result(timeout=10)
            finally:
                os.close(writer)
    finally:
        blocking.unlink()
    assert unavailable.status_code == 503
    assert unavailable.json() == {"detail": "Project health execution capacity is exhausted."}
    assert timed_out.status_code == 504
    assert fresh_project.report() == before


@pytest.mark.health
@pytest.mark.health_serial
@pytest.mark.health_process
def test_disconnect_releases_capacity(public_server: str, tmp_path: Path) -> None:
    address = urlparse(public_server)
    with httpx2.Client(base_url=public_server, timeout=20) as client:
        project = Factory(RemoteApi(client), Documents()).project(tmp_path)
        project.activate()
        before = project.report()
        blocking = tmp_path / "example-blocked.py"
        os.mkfifo(blocking)
        try:
            with socket.create_connection((address.hostname, address.port), timeout=10) as request:
                request.sendall(
                    (
                        f"GET {project.health_url()} HTTP/1.1\r\nHost: {address.netloc}\r\nConnection: close\r\n\r\n"
                    ).encode()
                )
                writer = BlockedSource(blocking).wait_for_reader()
            blocking.unlink()
            try:
                deadline = monotonic() + 10
                recovered = client.get(project.health_url())
                while recovered.status_code == 503 and monotonic() < deadline:
                    sleep(0.05)
                    recovered = client.get(project.health_url())
                assert recovered.status_code == 200, recovered.text
                assert recovered.json() == before
            finally:
                os.close(writer)
        finally:
            blocking.unlink(missing_ok=True)
        assert project.report() == before
