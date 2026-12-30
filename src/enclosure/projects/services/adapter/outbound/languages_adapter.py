from dataclasses import dataclass

from wireup import injectable

from .....languages.services.adapter.inbound.language_catalog_adapter import LanguageCatalogAdapter
from .....shared import FilesPackage
from ...stack.model import DetectedStack


@injectable
@dataclass(frozen=True)
class LanguagesAdapter:
    languages: LanguageCatalogAdapter

    def sniff_project(self, files: FilesPackage) -> DetectedStack:
        language, version, manager = self.languages.detect(files.mapping.keys())
        return DetectedStack(
            language=language,
            language_version=version,
            package_manager=manager,
        )
