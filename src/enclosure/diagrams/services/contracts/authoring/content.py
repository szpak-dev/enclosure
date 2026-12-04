from dataclasses import dataclass

from wireup import injectable

from .....shared.contracts.authoring import AuthoringContentPage
from ....errors import DiagramsError
from .model_service import UniversalModelService


@injectable
@dataclass(frozen=True)
class AuthoringContentService:
    models: UniversalModelService

    def read_model(self, model_revision: str, offset: int, limit: int) -> AuthoringContentPage:
        model = self.models.get_model(model_revision)
        return self.page(model.revision, model.model_dump_json(), offset, limit)

    def read_context(
        self, diagram_set_id: str, expected_revision: str, offset: int, limit: int
    ) -> AuthoringContentPage:
        context = self.models.get_context(diagram_set_id)
        if context.revision != expected_revision:
            raise DiagramsError("Authoring context changed; read its current revision before continuing.")
        return self.page(context.revision, context.model_dump_json(), offset, limit)

    def page(self, revision: str, content: str, offset: int, limit: int) -> AuthoringContentPage:
        if offset > len(content):
            raise DiagramsError("The requested offset exceeds the authoring document length.")
        selected = content[offset : offset + limit]
        next_offset = offset + len(selected)
        return AuthoringContentPage(
            revision=revision,
            offset=offset,
            limit=limit,
            total_characters=len(content),
            content=selected,
            has_more=next_offset < len(content),
            next_offset=next_offset,
        )
