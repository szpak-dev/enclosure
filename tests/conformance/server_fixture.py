import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import monotonic, sleep

import httpx2


@dataclass(frozen=True)
class Server:
    root: Path
    state: Path
    port: int
    environment: dict[str, str]

    def migrate(self) -> None:
        migrated = subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            cwd=self.root,
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert migrated.returncode == 0, migrated.stderr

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
