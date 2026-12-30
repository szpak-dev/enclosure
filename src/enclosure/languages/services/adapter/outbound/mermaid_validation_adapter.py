from dataclasses import dataclass

from wireup import injectable

from .....diagrams.services.adapter.inbound.diagram_syntax_adapter import DiagramSyntaxAdapter
from .....shared.errors import DomainError
from ...errors import LanguagesError


@injectable
@dataclass(frozen=True)
class MermaidValidationAdapter:
    syntax: DiagramSyntaxAdapter

    def validate(self, content: str) -> None:
        try:
            self.syntax.recognize(content)
        except DomainError as error:
            raise LanguagesError(str(error)) from error
