from collections.abc import Callable
from contextvars import Token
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

    def record(self, outcomes: tuple[CacheOutcome, ...]) -> None:
        self.diagnostics.record(outcomes)

    def set_reporter(
        self, reporter: Callable[[tuple[CacheOutcome, ...]], None]
    ) -> Token[tuple[Callable[[tuple[CacheOutcome, ...]], None], ...]]:
        return self.diagnostics.set_reporter(reporter)

    def reset_reporter(self, token: Token[tuple[Callable[[tuple[CacheOutcome, ...]], None], ...]]) -> None:
        self.diagnostics.reset_reporter(token)
