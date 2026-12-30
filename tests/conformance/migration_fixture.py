import subprocess
import sys
from dataclasses import dataclass
from enum import StrEnum

from .server_fixture import Server


class MigrationTarget(StrEnum):
    BEFORE_CONFORMANCE_OUTLINE = "0016_recover_guidance_authority"
    BEFORE_INVENTORY = "0013_active_workspace"
    BEFORE_OMISSIONS = "0011_clear_obsolete_health_artifacts"
    BEFORE_ACTIVE_WORKSPACE = "0012_conformance_runtime_and_omissions"


@dataclass(frozen=True)
class MigrationFixture:
    server: Server

    def apply(self, *targets: MigrationTarget) -> None:
        result = subprocess.run(
            [sys.executable, "manage.py", "migrate", "projects", *targets, "--noinput"],
            cwd=self.server.root,
            env=self.server.environment,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0, result.stderr
