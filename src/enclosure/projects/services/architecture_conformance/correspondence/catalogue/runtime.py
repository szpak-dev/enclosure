from dataclasses import dataclass

from wireup import injectable

from ......shared.contracts.correspondence import ProfileRevision
from ......shared.contracts.identity import ConformanceEngineRevision, ConformanceRuntimeRevision
from .service import CorrespondenceCatalogue


@injectable
@dataclass(frozen=True)
class ConformanceRuntimeIdentityService:
    catalogue: CorrespondenceCatalogue

    def capture(self) -> ConformanceRuntimeRevision:
        return ConformanceRuntimeRevision(
            engine_revision=ConformanceEngineRevision.UNIVERSAL_V6,
            profiles=tuple(sorted(self.catalogue.profiles, key=ProfileRevision.model_dump_json)),
        )
