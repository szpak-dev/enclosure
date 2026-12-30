from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

from .errors import LanguagesError


class PackageManagerCommand(StrEnum):
    INIT = "init"
    INSTALL = "install"
    ADD_RUNTIME = "add_runtime"
    ADD_DEVELOPMENT = "add_development"
    ADD_OPTIONAL = "add_optional"
    ADD_PEER = "add_peer"
    REMOVE = "remove"
    UPDATE = "update"
    LOCK = "lock"
    RUN = "run"
    PUBLISH = "publish"
    AUDIT = "audit"


class ToolCommand(StrEnum):
    INIT = "init"
    CHECK = "check"
    FIX = "fix"
    TEST = "test"
    COVERAGE = "coverage"
    BUILD = "build"
    SERVE = "serve"
    AUDIT = "audit"
    RENDER = "render"


class ToolRole(StrEnum):
    BUILD = "build"
    COVERAGE = "coverage"
    DEVELOPMENT_RUNNER = "development_runner"
    DIAGRAM_RENDERER = "diagram_renderer"
    DIAGRAM_VALIDATOR = "diagram_validator"
    DOCUMENTATION = "documentation"
    FORMATTER = "formatter"
    LINTER = "linter"
    SECURITY = "security"
    TEST_RUNNER = "test_runner"
    TYPE_CHECKER = "type_checker"


class VersionProviderKind(StrEnum):
    ENDOFLIFE = "endoflife"
    NPM = "npm"


type VersionPathItem = str | int


@dataclass(frozen=True)
class VersionProvider:
    kind: VersionProviderKind
    url: str
    result_path: tuple[VersionPathItem, ...]


@dataclass(frozen=True)
class PackageManager:
    id: str
    name: str
    executable: str
    manifest_paths: tuple[str, ...]
    lockfile_paths: tuple[str, ...]
    registry_url: str
    package_url_type: str
    version_constraint: str
    supports_workspaces: bool
    commit_lockfiles: bool
    commands: dict[PackageManagerCommand, str]


@dataclass(frozen=True)
class Tool:
    id: str
    name: str
    roles: tuple[ToolRole, ...]
    executable: str
    package_name: str
    stable_version: str
    homepage_url: str
    config_paths: tuple[str, ...]
    default_enabled: bool
    commands: dict[ToolCommand, str]


class Language(ABC):
    id: str
    name: str
    executable: str
    requires_extraction: bool
    source_extensions: tuple[str, ...]
    aliases: tuple[str, ...]
    package_managers: tuple[PackageManager, ...]
    tools: tuple[Tool, ...]
    stable_version: str
    version_provider: VersionProvider

    @abstractmethod
    def validate(self, path: str, content: str) -> None:
        if any(part in {".", ".."} for part in path.split("/")):
            raise LanguagesError(f"Invalid source path: {path!r}")
