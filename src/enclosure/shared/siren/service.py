from dataclasses import dataclass, field
from threading import RLock

from django.conf import settings
from sirenity import SirenConfiguration, siren_configuration
from wireup import injectable

from .model import SirenTransport


@injectable
@dataclass(frozen=True)
class SirenConfigurationService:
    _configurations: dict[SirenTransport, SirenConfiguration] = field(
        default_factory=dict, init=False, repr=False, compare=False
    )
    _lock: RLock = field(default_factory=RLock, init=False, repr=False, compare=False)

    @property
    def http(self) -> SirenConfiguration:
        return self._configuration(SirenTransport.HTTP)

    @property
    def mcp(self) -> SirenConfiguration:
        return self._configuration(SirenTransport.MCP)

    def _configuration(self, transport: SirenTransport) -> SirenConfiguration:
        with self._lock:
            if transport not in self._configurations:
                declaration = settings.SIRENITY
                self._configurations[transport] = siren_configuration(
                    openapi=declaration[transport],
                    source_path=declaration["SOURCE_PATH"],
                    public_path=declaration["PUBLIC_PATH"],
                    policy=declaration["POLICY"],
                    profiles=tuple(declaration["PROFILES"]),
                )
            return self._configurations[transport]
