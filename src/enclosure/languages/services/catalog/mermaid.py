from dataclasses import dataclass
from typing import ClassVar

from wireup import injectable

from ..adapter.outbound.mermaid_validation_adapter import MermaidValidationAdapter
from ..model import Language, PackageManager, Tool, ToolCommand, ToolRole, VersionProvider, VersionProviderKind


@injectable(as_type=Language, qualifier="mermaid")
@dataclass(frozen=True)
class Mermaid(Language):
    validation: MermaidValidationAdapter

    id: ClassVar[str] = "mermaid"
    name: ClassVar[str] = "Mermaid"
    executable: ClassVar[str] = "mmdc"
    requires_extraction: ClassVar[bool] = False
    source_extensions: ClassVar[tuple[str, ...]] = (".mermaid", ".mmd")
    aliases: ClassVar[tuple[str, ...]] = ()

    def validate(self, path: str, content: str) -> None:
        super().validate(path, content)
        self.validation.validate(content)

    package_managers: ClassVar[tuple[PackageManager, ...]] = ()
    tools: ClassVar[tuple[Tool, ...]] = (
        Tool(
            id="mermaid-cli",
            name="Mermaid CLI",
            roles=(ToolRole.DIAGRAM_RENDERER, ToolRole.DIAGRAM_VALIDATOR),
            executable="mmdc",
            package_name="@mermaid-js/mermaid-cli",
            stable_version="",
            homepage_url="https://mermaid.js.org/",
            config_paths=("mermaid.config.json",),
            default_enabled=True,
            commands={ToolCommand.RENDER: "mmdc -i {input} -o {output}"},
        ),
    )
    stable_version: ClassVar[str] = ""
    version_provider: ClassVar[VersionProvider] = VersionProvider(
        kind=VersionProviderKind.NPM,
        url="https://registry.npmjs.org/mermaid/latest",
        result_path=("version",),
    )
