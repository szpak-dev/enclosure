from dataclasses import dataclass

from modwire.application import CacheOutcome
from wireup import injectable

from .....diagnostics.services.adapter.inbound.cache_diagnostics_adapter import CacheDiagnosticsAdapter


@injectable
@dataclass(frozen=True)
class CacheObservationAdapter:
    diagnostics: CacheDiagnosticsAdapter

    def begin(self) -> None:
        self.diagnostics.begin()

    def read(self) -> tuple[CacheOutcome, ...]:
        return self.diagnostics.read()

    def reset(self) -> None:
        self.diagnostics.reset()
