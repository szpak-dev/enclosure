import os
import socket
from collections.abc import Iterator
from pathlib import Path

import pytest
from django.test import Client

from .fixtures import Api, Authoring, Documents, Factory, Project
from .server_fixture import Server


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
def server(tmp_path_factory: pytest.TempPathFactory) -> Server:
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
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    instance = Server(root, state, port, environment)
    instance.migrate()
    return instance


@pytest.fixture(scope="module")
def public_server(server: Server) -> Iterator[str]:
    with server.running() as url:
        yield url
