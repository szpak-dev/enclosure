import subprocess
import sys
from dataclasses import dataclass
from enum import StrEnum

from .server_fixture import Server


class MigrationTarget(StrEnum):
    BEFORE = "0011_clear_obsolete_health_artifacts"
    CURRENT = "0012_conformance_runtime_and_omissions"


@dataclass(frozen=True)
class MigrationFixture:
    server: Server

    def apply(self, target: MigrationTarget) -> None:
        result = subprocess.run(
            [sys.executable, "manage.py", "migrate", "projects", target, "--noinput"],
            cwd=self.server.root,
            env=self.server.environment,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0, result.stderr
