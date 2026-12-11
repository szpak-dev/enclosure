import json
from dataclasses import dataclass, replace
from pathlib import Path
from shutil import copytree, ignore_patterns

from pydantic import JsonValue

from .server_fixture import Server


@dataclass(frozen=True)
class ProviderFixture:
    directory: Path = Path(__file__).parents[1] / "fixtures" / "conformance" / "provider"

    def profile(self) -> dict[str, JsonValue]:
        return json.loads((self.directory / "profile.json").read_text())

    def install(self, server: Server, root: Path, conflict: bool = False) -> Server:
        copytree(server.root / "src", root / "src", ignore=ignore_patterns("__pycache__"))
        package = (
            root
            / "src"
            / "enclosure"
            / "projects"
            / "services"
            / "architecture_conformance"
            / "correspondence"
            / "languages"
            / "example"
        )
        package.mkdir()
        (package / "__init__.py").touch()
        (package / "provider.py").write_text((self.directory / "provider.py.fixture").read_text())
        if conflict:
            (package / "conflict.py").write_text((self.directory / "conflict.py.fixture").read_text())
        return replace(server, root=root)
