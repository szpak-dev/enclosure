from dataclasses import dataclass, field
from enum import StrEnum
from threading import RLock
from urllib.parse import quote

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

    def browser_target(self, operation: StrEnum, **parameters: str) -> str:
        (route,) = (item for item in self.http.adapter().routes if item.operation_id == operation.value)
        return "#" + route.public_path.format_map({key: quote(value, safe="") for key, value in parameters.items()})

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
