import os
import socket
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from time import monotonic, sleep

import httpx2
import pytest
from django.test import Client

from .fixtures import Api, Authoring, Documents, Factory, Project


@pytest.fixture
def factory(client: Client) -> Factory:
    return Factory(Api(client), Documents())


@pytest.fixture
def authoring(factory: Factory) -> Authoring:
    return factory.authoring()


@pytest.fixture
def project(factory: Factory, tmp_path: Path) -> Project:
    return factory.project(tmp_path)


@pytest.fixture(scope="module")
def public_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    root = Path(__file__).parents[2]
    state = tmp_path_factory.mktemp("example-server")
    environment = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{state / 'database.sqlite3'}",
        "DATABASE_HOST": "",
        "DATABASE_PORT": "",
        "DEBUG": "0",
        "ALLOWED_HOSTS": "localhost,127.0.0.1",
        "PROJECT_HEALTH_CACHE_DIRECTORY": str(state / "health-cache"),
        "MODWIRE_CACHE_DIRECTORY": str(state / "modwire-cache"),
        "PROJECT_HEALTH_TIMEOUT_SECONDS": "60",
    }
    migrated = subprocess.run(
        [sys.executable, "manage.py", "migrate", "--noinput"],
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert migrated.returncode == 0, migrated.stderr
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with (state / "server.log").open("w+") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "enclosure.core.asgi:application",
                "--app-dir",
                "src",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            cwd=root,
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = monotonic() + 45
            ready = False
            with httpx2.Client(timeout=1) as client:
                while monotonic() < deadline and process.poll() is None:
                    try:
                        ready = client.get(url + "/api/diagrams/kinds").status_code == 200
                    except httpx2.TransportError:
                        ready = False
                    if ready:
                        break
                    sleep(0.1)
            log.flush()
            log.seek(0)
            assert ready, log.read()
            yield url
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
