import json
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from shutil import copytree, ignore_patterns
from string import Template

from pydantic import JsonValue

from .server_fixture import Server


class ProviderVariant(StrEnum):
    ORIGINAL = "1"
    REVISED = "2"


@dataclass(frozen=True)
class ProviderFixture:
    directory: Path = Path(__file__).parents[1] / "fixtures" / "conformance" / "provider"

    def profile(self) -> dict[str, JsonValue]:
        return json.loads((self.directory / "profile.json").read_text())

    def install(
        self,
        server: Server,
        root: Path,
        conflict: bool = False,
        variant: ProviderVariant = ProviderVariant.ORIGINAL,
    ) -> Server:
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
        provider = Template((self.directory / "provider.py.fixture").read_text())
        (package / "provider.py").write_text(provider.substitute(example_version=variant))
        if conflict:
            (package / "conflict.py").write_text((self.directory / "conflict.py.fixture").read_text())
        return replace(server, root=root)
