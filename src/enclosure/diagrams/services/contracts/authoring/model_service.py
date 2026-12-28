import hashlib
import json
from dataclasses import dataclass

from django.db import transaction
from pydantic import JsonValue, ValidationError
from wireup import injectable

from .....shared.contracts.authoring import (
    BindAuthoringModel,
    DeclarationModelBinding,
    DiagramAuthoringContext,
    PublishUniversalModel,
)
from .....shared.contracts.errors import UniversalContractError
from .....shared.contracts.universal import StructuralDiagramKind, UniversalContractModel, VocabularyRevision
from .....shared.contracts.vocabulary import UniversalVocabulary
from ....errors import DiagramsError
from ....models import Diagram
from .repository import UniversalModelRepository


@injectable
@dataclass(frozen=True)
class UniversalModelService:
    repository: UniversalModelRepository

    def publish(self, input: PublishUniversalModel) -> UniversalContractModel:
        ordered = tuple(
            item.canonical()
            for item in sorted(input.types, key=lambda item: (item.identity.namespace, item.identity.key))
        )
        payload = input.model_copy(update={"types": ordered})
        if input.vocabulary_revision == VocabularyRevision.V1:
            revision = self.digest(payload.model_dump_json(exclude={"vocabulary_revision"}))
        else:
            revision = self.digest(payload.model_dump_json())
        try:
            model = UniversalContractModel(
                revision=revision, vocabulary_revision=input.vocabulary_revision, types=ordered
            )
            UniversalVocabulary(revision=input.vocabulary_revision).validate(model)
        except UniversalContractError as error:
            raise DiagramsError(str(error)) from error
        except ValidationError as error:
            raise DiagramsError("The declared universal structure is invalid.") from error
        with transaction.atomic():
            return self.repository.publish(model)

    def initialize(
        self, diagram_set_id: str, model_revision: str, bindings: tuple[DeclarationModelBinding, ...]
    ) -> DiagramAuthoringContext:
        model = self.get_model(model_revision)
        with transaction.atomic():
            context = self.context(diagram_set_id, model, bindings)
            return self.repository.create_context(diagram_set_id, context)

    def bind(self, diagram_set_id: str, input: BindAuthoringModel) -> DiagramAuthoringContext:
        model = self.get_model(input.model_revision)
        with transaction.atomic():
            context = self.context(diagram_set_id, model, input.bindings)
            return self.repository.bind(diagram_set_id, input.expected_context_revision, context)

    def get_context(self, diagram_set_id: str) -> DiagramAuthoringContext:
        return self.repository.get_context(diagram_set_id)

    def get_model(self, model_revision: str) -> UniversalContractModel:
        return self.repository.get_model(model_revision)

    def lock_context(self, diagram_set_id: str) -> DiagramAuthoringContext:
        return self.repository.lock_context(diagram_set_id)

    def context(
        self, diagram_set_id: str, model: UniversalContractModel, bindings: tuple[DeclarationModelBinding, ...]
    ) -> DiagramAuthoringContext:
        ordered = tuple(sorted(bindings, key=lambda item: (item.diagram_id, item.class_element_id)))
        ids = {binding.diagram_id for binding in ordered}
        owned = set(
            Diagram.objects.filter(
                diagram_set_id=diagram_set_id, id__in=ids, kind=StructuralDiagramKind.CLASS_DIAGRAM
            ).values_list("id", flat=True)
        )
        if ids != owned:
            raise DiagramsError("Declaration bindings must belong to ClassDiagrams in this diagram set.")
        payload: JsonValue = {
            "model": model.model_dump_json(),
            "bindings": [binding.model_dump_json() for binding in ordered],
        }
        try:
            return DiagramAuthoringContext(revision=self.digest(payload), model=model, bindings=ordered)
        except ValidationError as error:
            raise DiagramsError("The declared universal structure is invalid.") from error

    def digest(self, payload: JsonValue) -> str:
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
