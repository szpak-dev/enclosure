import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic, sleep
from urllib.parse import urlsplit

import httpx2
import psycopg
from psycopg import sql


@dataclass(frozen=True)
class Database:
    root: Path
    name: str
    url: str = field(repr=False)

    def execute(self, statement: sql.Composed) -> None:
        with psycopg.connect(self.url, autocommit=True) as connection:
            connection.execute(statement)

    def create(self) -> None:
        self.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))

    def clone(self, template: str) -> None:
        self.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(sql.Identifier(self.name), sql.Identifier(template))
        )

    def drop(self) -> None:
        self.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def environment(self) -> dict[str, str]:
        return {
            **os.environ,
            "DATABASE_URL": urlsplit(self.url)._replace(path=f"/{self.name}").geturl(),
        }

    def migrate(self) -> None:
        migrated = subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            cwd=self.root,
            env=self.environment(),
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert migrated.returncode == 0, migrated.stderr


@dataclass(frozen=True)
class Server:
    root: Path
    state: Path
    port: int
    environment: dict[str, str] = field(repr=False)

    @contextmanager
    def running(self) -> Iterator[str]:
        url = f"http://127.0.0.1:{self.port}"
        with (self.state / "server.log").open("w+") as log:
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
                    str(self.port),
                ],
                cwd=self.root,
                env=self.environment,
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
