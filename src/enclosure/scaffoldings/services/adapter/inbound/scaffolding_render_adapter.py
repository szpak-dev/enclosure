from dataclasses import dataclass

from pydantic import JsonValue
from wireup import injectable

from ...facade import ScaffoldingService
from ...renderings.model import RenderedFile


@injectable
@dataclass(frozen=True)
class ScaffoldingRenderAdapter:
    scaffoldings: ScaffoldingService

    def require(self, scaffolding_id: str) -> None:
        self.scaffoldings.get(scaffolding_id)

    def render(self, scaffolding_id: str, parameters: dict[str, JsonValue]) -> tuple[RenderedFile, ...]:
        return self.scaffoldings.render_files(scaffolding_id, parameters)
