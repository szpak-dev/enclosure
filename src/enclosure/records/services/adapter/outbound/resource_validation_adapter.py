from dataclasses import dataclass

from wireup import injectable

from .....languages.services.adapter.inbound.language_catalog_adapter import LanguageCatalogAdapter
from .....shared import DomainError
from ....errors import RecordsError


@injectable
@dataclass(frozen=True)
class ResourceValidationAdapter:
    languages: LanguageCatalogAdapter

    def validate(self, language: str, path: str, content: str) -> None:
        try:
            self.languages.validate_source(language, path, content)
        except DomainError as error:
            raise RecordsError(str(error)) from error
