from collections.abc import Collection
from dataclasses import dataclass

from wireup import injectable

from ...facade import LanguagesService


@injectable
@dataclass(frozen=True)
class LanguageCatalogAdapter:
    languages: LanguagesService

    def detect(self, paths: Collection[str]) -> tuple[str, str, str]:
        language, manager = self.languages.recognize_package_manager(paths)
        return language.id, language.stable_version, manager.id

    def validate_source(self, language: str, path: str, content: str) -> None:
        self.languages.validate_source(language, path, content)
