import os
import socket
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from django.test import Client
from pytest_django.plugin import DjangoDbBlocker

from .fixtures import Api, Authoring, DependencyNames, Document, Documents, Factory, Language, Project, Source
from .server_fixture import Database, Server


@pytest.fixture(scope="module")
def documents() -> Documents:
    return Documents()


@pytest.fixture
def factory(client: Client, documents: Documents) -> Factory:
    return Factory(Api(client), documents)


@pytest.fixture
def authoring(factory: Factory) -> Authoring:
    return factory.authoring()


@pytest.fixture
def fresh_project(factory: Factory, tmp_path: Path) -> Project:
    return factory.project(tmp_path)


@pytest.fixture(scope="module")
def project_language() -> Language:
    return Language.PYTHON


@pytest.fixture(scope="module")
def project_document() -> Document:
    return Document.CLASS


@pytest.fixture(scope="module")
def project_seed(
    documents: Documents,
    project_document: Document,
    project_language: Language,
    django_db_setup: None,
    django_db_blocker: DjangoDbBlocker,
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[Project]:
    with (
        django_db_blocker.unblock(),
        Factory(
            Api(Client()),
            documents,
            DependencyNames(
                "Example shared guidance", "example-shared", "Example shared record", "Example shared package"
            ),
        ).seed(
            tmp_path_factory.mktemp("example-project"), document=project_document, language=project_language
        ) as seed,
    ):
        yield seed


@pytest.fixture
def project(project_seed: Project, client: Client, project_language: Language) -> Iterator[Project]:
    with project_seed.isolated(Api(client), language=project_language) as instance:
        yield instance


@pytest.fixture(scope="module")
def large_project_seed(
    django_db_setup: None, django_db_blocker: DjangoDbBlocker, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[Project]:
    with (
        django_db_blocker.unblock(),
        Factory(
            Api(Client()),
            Documents(),
            DependencyNames("Pagination guidance", "pagination", "Pagination record", "Pagination package"),
        ).seed(
            tmp_path_factory.mktemp("pagination-project"),
            Document.MANY_PROPERTIES_CLASS,
            Source.MANY_MISMATCHES,
        ) as seed,
    ):
        yield seed


@pytest.fixture
def large_project(large_project_seed: Project, client: Client) -> Iterator[Project]:
    with large_project_seed.isolated(Api(client), Source.MANY_MISMATCHES) as instance:
        yield instance


@pytest.fixture(scope="session")
def server_database(django_db_setup: None) -> Iterator[Database]:
    database = Database(Path(__file__).parents[2], uuid4().hex, os.environ["DATABASE_URL"])
    database.create()
    try:
        database.migrate()
        yield database
    finally:
        database.drop()


@pytest.fixture(scope="module")
def server(tmp_path_factory: pytest.TempPathFactory, server_database: Database) -> Iterator[Server]:
    root = Path(__file__).parents[2]
    state = tmp_path_factory.mktemp("example-server")
    database = Database(root, uuid4().hex, server_database.url)
    environment = {
        **database.environment(),
        "DEBUG": "0",
        "ALLOWED_HOSTS": "localhost,127.0.0.1",
        "PROJECT_HEALTH_CACHE_DIRECTORY": str(state / "health-cache"),
        "MODWIRE_CACHE_DIRECTORY": str(state / "modwire-cache"),
        "PROJECT_HEALTH_TIMEOUT_SECONDS": "60",
    }
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    database.clone(server_database.name)
    try:
        yield Server(root, state, port, environment)
    finally:
        database.drop()


@pytest.fixture(scope="module")
def public_server(server: Server) -> Iterator[str]:
    with server.running() as url:
        yield url
