from wireup import injectable

from ..model import (
    Language,
    PackageManager,
    PackageManagerCommand,
    Tool,
    ToolCommand,
    ToolRole,
    VersionProvider,
    VersionProviderKind,
)


@injectable(as_type=Language, qualifier="python")
class Python(Language):
    id: str = "python"
    name: str = "Python"
    executable: str = "python"
    requires_extraction: bool = True
    source_extensions: tuple[str, ...] = (".py",)
    aliases: tuple[str, ...] = ("py",)

    def validate(self, path: str, content: str) -> None:
        super().validate(path, content)

    package_managers: tuple[PackageManager, ...] = (
        PackageManager(
            id="uv",
            name="UV",
            executable="uv",
            manifest_paths=("pyproject.toml",),
            lockfile_paths=("uv.lock",),
            registry_url="https://pypi.org/simple",
            package_url_type="pypi",
            version_constraint="pep440",
            supports_workspaces=True,
            commit_lockfiles=True,
            commands={
                PackageManagerCommand.INIT: "uv init",
                PackageManagerCommand.INSTALL: "uv sync",
                PackageManagerCommand.ADD_RUNTIME: "uv add {package}",
                PackageManagerCommand.ADD_DEVELOPMENT: "uv add --dev {package}",
                PackageManagerCommand.ADD_OPTIONAL: "uv add --optional {group} {package}",
                PackageManagerCommand.REMOVE: "uv remove {package}",
                PackageManagerCommand.UPDATE: "uv lock --upgrade",
                PackageManagerCommand.LOCK: "uv lock",
                PackageManagerCommand.RUN: "uv run {command}",
                PackageManagerCommand.PUBLISH: "uv publish",
            },
        ),
    )
    tools: tuple[Tool, ...] = (
        Tool(
            id="ruff",
            name="Ruff",
            roles=(ToolRole.FORMATTER, ToolRole.LINTER),
            executable="ruff",
            package_name="ruff",
            stable_version="",
            homepage_url="https://docs.astral.sh/ruff/",
            config_paths=(),
            default_enabled=True,
            commands={
                ToolCommand.CHECK: "ruff check . && ruff format --check .",
                ToolCommand.FIX: "ruff check --fix . && ruff format .",
            },
        ),
        Tool(
            id="basedpyright",
            name="basedpyright",
            roles=(ToolRole.TYPE_CHECKER,),
            executable="basedpyright",
            package_name="basedpyright",
            stable_version="",
            homepage_url="https://docs.basedpyright.com/",
            config_paths=("pyrightconfig.json",),
            default_enabled=True,
            commands={ToolCommand.CHECK: "basedpyright"},
        ),
        Tool(
            id="pytest",
            name="pytest",
            roles=(ToolRole.TEST_RUNNER,),
            executable="pytest",
            package_name="pytest",
            stable_version="",
            homepage_url="https://docs.pytest.org/",
            config_paths=("pyproject.toml",),
            default_enabled=True,
            commands={ToolCommand.TEST: "pytest"},
        ),
        Tool(
            id="coverage",
            name="coverage.py",
            roles=(ToolRole.COVERAGE,),
            executable="coverage",
            package_name="coverage",
            stable_version="",
            homepage_url="https://coverage.readthedocs.io/",
            config_paths=(".coveragerc", "pyproject.toml"),
            default_enabled=True,
            commands={ToolCommand.COVERAGE: "coverage run -m pytest && coverage report"},
        ),
        Tool(
            id="build",
            name="build",
            roles=(ToolRole.BUILD,),
            executable="python",
            package_name="build",
            stable_version="",
            homepage_url="https://build.pypa.io/",
            config_paths=("pyproject.toml",),
            default_enabled=True,
            commands={ToolCommand.BUILD: "python -m build"},
        ),
        Tool(
            id="mkdocs",
            name="MkDocs",
            roles=(ToolRole.DOCUMENTATION,),
            executable="mkdocs",
            package_name="mkdocs",
            stable_version="",
            homepage_url="https://www.mkdocs.org/",
            config_paths=("mkdocs.yml",),
            default_enabled=False,
            commands={ToolCommand.BUILD: "mkdocs build", ToolCommand.SERVE: "mkdocs serve"},
        ),
    )
    stable_version: str = ""
    version_provider: VersionProvider = VersionProvider(
        kind=VersionProviderKind.ENDOFLIFE,
        url="https://endoflife.date/api/python.json",
        result_path=(0, "latest"),
    )
