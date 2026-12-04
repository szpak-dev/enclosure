from dataclasses import dataclass

from django.db import IntegrityError, connection, transaction
from wireup import injectable

from .....shared.contracts.authoring import DiagramAuthoringContext
from .....shared.contracts.universal import UniversalContractModel
from ....errors import DiagramsError
from ....models import DiagramSet, DiagramSetAuthoringContext, UniversalModelRevision


@injectable
@dataclass(frozen=True)
class UniversalModelRepository:
    def publish(self, model: UniversalContractModel) -> UniversalContractModel:
        stored, _ = UniversalModelRevision.objects.get_or_create(
            revision=model.revision, defaults={"document": model.model_dump_json()}
        )
        result = UniversalContractModel.model_validate_json(stored.document)
        if result != model:
            raise DiagramsError("Immutable model revision conflicts with existing content.")
        return result

    def get_model(self, model_revision: str) -> UniversalContractModel:
        try:
            stored = UniversalModelRevision.objects.get(pk=model_revision)
        except UniversalModelRevision.DoesNotExist as error:
            raise DiagramsError(f"Universal model revision {model_revision!r} does not exist.") from error
        return UniversalContractModel.model_validate_json(stored.document)

    def create_context(self, diagram_set_id: str, context: DiagramAuthoringContext) -> DiagramAuthoringContext:
        if not connection.in_atomic_block:
            raise DiagramsError("Context initialization requires the caller transaction.")
        DiagramSet.objects.select_for_update().get(pk=diagram_set_id)
        if DiagramSetAuthoringContext.objects.filter(pk=diagram_set_id).exists():
            raise DiagramsError("Diagram set already has an authoring context.")
        try:
            with transaction.atomic():
                DiagramSetAuthoringContext.objects.create(
                    diagram_set_id=diagram_set_id, revision=context.revision, document=context.model_dump_json()
                )
        except IntegrityError as error:
            raise DiagramsError("Authoring context initialization conflicted with another write.") from error
        return context

    def get_context(self, diagram_set_id: str) -> DiagramAuthoringContext:
        try:
            stored = DiagramSetAuthoringContext.objects.get(pk=diagram_set_id)
        except DiagramSetAuthoringContext.DoesNotExist as error:
            raise DiagramsError("Initialize an explicit authoring model for this diagram set first.") from error
        return DiagramAuthoringContext.model_validate_json(stored.document)

    def lock_context(self, diagram_set_id: str) -> DiagramAuthoringContext:
        if not connection.in_atomic_block:
            raise DiagramsError("Context locking requires the caller transaction.")
        try:
            stored = DiagramSetAuthoringContext.objects.select_for_update().get(pk=diagram_set_id)
        except DiagramSetAuthoringContext.DoesNotExist as error:
            raise DiagramsError("Diagram set has no authoring context.") from error
        return DiagramAuthoringContext.model_validate_json(stored.document)

    def bind(
        self, diagram_set_id: str, expected_revision: str, context: DiagramAuthoringContext
    ) -> DiagramAuthoringContext:
        current = self.lock_context(diagram_set_id)
        if current.revision != expected_revision:
            raise DiagramsError("Authoring context revision conflict.")
        DiagramSetAuthoringContext.objects.filter(pk=diagram_set_id).update(
            revision=context.revision, document=context.model_dump_json()
        )
        return context
