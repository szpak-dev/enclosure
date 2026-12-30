from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import JsonValue
from wireup import injectable

from .....scaffoldings.services.adapter.inbound.scaffolding_render_adapter import ScaffoldingRenderAdapter
from ...generation.model import GeneratedFile


@injectable
@dataclass(frozen=True)
class ScaffoldingsAdapter:
    scaffoldings: ScaffoldingRenderAdapter

    def check_scaffolding_existence(self, scaffolding_id: str) -> None:
        self.scaffoldings.require(scaffolding_id)

    def render(
        self,
        scaffolding_id: str,
        parameters: Mapping[str, JsonValue],
    ) -> tuple[GeneratedFile, ...]:
        return tuple(
            GeneratedFile(path=file.path, content=file.content, overwrite=file.overwrite)
            for file in self.scaffoldings.render(scaffolding_id, dict(parameters))
        )
