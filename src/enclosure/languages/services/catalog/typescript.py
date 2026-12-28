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


@injectable(as_type=Language, qualifier="typescript")
class Typescript(Language):
    id: str = "typescript"
    name: str = "TypeScript"
    executable: str = "tsc"
    requires_extraction: bool = True
    source_extensions: tuple[str, ...] = (".tsx", ".ts", ".jsx", ".js")
    aliases: tuple[str, ...] = ("ts",)

    def validate(self, path: str, content: str) -> None:
        super().validate(path, content)

    package_managers: tuple[PackageManager, ...] = (
        PackageManager(
            id="npm",
            name="NPM",
            executable="npm",
            manifest_paths=("package.json",),
            lockfile_paths=("package-lock.json",),
            registry_url="https://registry.npmjs.org",
            package_url_type="npm",
            version_constraint="semver",
            supports_workspaces=True,
            commit_lockfiles=True,
            commands={
                PackageManagerCommand.INIT: "npm init",
                PackageManagerCommand.INSTALL: "npm install",
                PackageManagerCommand.ADD_RUNTIME: "npm install {package}",
                PackageManagerCommand.ADD_DEVELOPMENT: "npm install --save-dev {package}",
                PackageManagerCommand.ADD_OPTIONAL: "npm install --save-optional {package}",
                PackageManagerCommand.ADD_PEER: "npm install --save-peer {package}",
                PackageManagerCommand.REMOVE: "npm uninstall {package}",
                PackageManagerCommand.UPDATE: "npm update",
                PackageManagerCommand.LOCK: "npm install --package-lock-only",
                PackageManagerCommand.RUN: "npm run {command}",
                PackageManagerCommand.PUBLISH: "npm publish",
                PackageManagerCommand.AUDIT: "npm audit",
            },
        ),
    )
    tools: tuple[Tool, ...] = (
        Tool(
            id="typescript",
            name="TypeScript",
            roles=(ToolRole.TYPE_CHECKER, ToolRole.BUILD),
            executable="tsc",
            package_name="typescript",
            stable_version="",
            homepage_url="https://www.typescriptlang.org/",
            config_paths=("tsconfig.json",),
            default_enabled=True,
            commands={ToolCommand.CHECK: "tsc --noEmit", ToolCommand.BUILD: "tsc"},
        ),
        Tool(
            id="eslint",
            name="ESLint",
            roles=(ToolRole.LINTER,),
            executable="eslint",
            package_name="eslint",
            stable_version="",
            homepage_url="https://eslint.org/",
            config_paths=("eslint.config.js",),
            default_enabled=True,
            commands={ToolCommand.CHECK: "eslint .", ToolCommand.FIX: "eslint . --fix"},
        ),
        Tool(
            id="prettier",
            name="Prettier",
            roles=(ToolRole.FORMATTER,),
            executable="prettier",
            package_name="prettier",
            stable_version="",
            homepage_url="https://prettier.io/",
            config_paths=(".prettierrc",),
            default_enabled=True,
            commands={ToolCommand.CHECK: "prettier . --check", ToolCommand.FIX: "prettier . --write"},
        ),
        Tool(
            id="vitest",
            name="Vitest",
            roles=(ToolRole.TEST_RUNNER,),
            executable="vitest",
            package_name="vitest",
            stable_version="",
            homepage_url="https://vitest.dev/",
            config_paths=("vitest.config.ts",),
            default_enabled=True,
            commands={ToolCommand.TEST: "vitest run", ToolCommand.SERVE: "vitest"},
        ),
        Tool(
            id="vitest-v8",
            name="Vitest V8",
            roles=(ToolRole.COVERAGE,),
            executable="vitest",
            package_name="@vitest/coverage-v8",
            stable_version="",
            homepage_url="https://vitest.dev/guide/coverage",
            config_paths=("vitest.config.ts",),
            default_enabled=True,
            commands={ToolCommand.COVERAGE: "vitest run --coverage"},
        ),
        Tool(
            id="tsx",
            name="tsx",
            roles=(ToolRole.DEVELOPMENT_RUNNER,),
            executable="tsx",
            package_name="tsx",
            stable_version="",
            homepage_url="https://tsx.is/",
            config_paths=(),
            default_enabled=True,
            commands={ToolCommand.SERVE: "tsx watch {entrypoint}"},
        ),
        Tool(
            id="typedoc",
            name="TypeDoc",
            roles=(ToolRole.DOCUMENTATION,),
            executable="typedoc",
            package_name="typedoc",
            stable_version="",
            homepage_url="https://typedoc.org/",
            config_paths=("typedoc.json",),
            default_enabled=False,
            commands={ToolCommand.BUILD: "typedoc"},
        ),
    )
    stable_version: str = ""
    version_provider: VersionProvider = VersionProvider(
        kind=VersionProviderKind.NPM,
        url="https://registry.npmjs.org/typescript/latest",
        result_path=("version",),
    )
