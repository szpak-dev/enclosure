from dataclasses import dataclass

from wireup import injectable

from ....errors import DiagramsError
from ...catalog.service import DiagramCatalogService


@injectable
@dataclass(frozen=True)
class DiagramSyntaxAdapter:
    catalog: DiagramCatalogService

    def recognize(self, content: str) -> None:
        syntax = self.syntax(content)
        if not any(item["id"] == syntax for item in self.catalog.find_kinds()):
            raise DiagramsError(f"Unsupported diagram syntax: {syntax!r}")

    def syntax(self, content: str) -> str:
        lines = content.splitlines()
        first = next((index for index, line in enumerate(lines) if line.strip()), None)
        if first is not None and lines[first].strip() == "---":
            closing = next((index for index in range(first + 1, len(lines)) if lines[index].strip() == "---"), None)
            if closing is None:
                raise DiagramsError("Diagram frontmatter is not closed.")
            lines = lines[closing + 1 :]

        for line in lines:
            syntax = line.strip()
            if syntax and syntax != "---":
                return syntax.split(maxsplit=1)[0]
        raise DiagramsError("Diagram content is empty.")
