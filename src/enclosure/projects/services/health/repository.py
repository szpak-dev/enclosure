from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import QuerySet
from wireup import injectable

from ... import models
from ..contracts.repository import OperatingContractRepository
from .model import GuidanceRelationshipInput


@injectable
@dataclass
class GuidanceRelationshipRepository:
    contracts: OperatingContractRepository
    model: type[models.GuidanceRelationship] = field(default=models.GuidanceRelationship, init=False)

    def find(self, project_id: str) -> QuerySet[models.GuidanceRelationship]:
        return self.model.objects.filter(project_id=project_id).order_by("id")

    def find_page(self, project_id: str, offset: int, limit: int) -> QuerySet[models.GuidanceRelationship]:
        return self.find(project_id)[offset : offset + limit + 1]

    @transaction.atomic
    def replace(
        self,
        project_id: str,
        relationships: tuple[GuidanceRelationshipInput, ...],
    ) -> QuerySet[models.GuidanceRelationship]:
        self.contracts.lock_guidance()
        self.contracts.retain_authority(
            project_id,
            {key for pair in self.find(project_id).values_list("source_record_id", "target_record_id") for key in pair}
            - {key for row in relationships for key in (row.source_record_id, row.target_record_id)},
        )
        self.model.objects.filter(project_id=project_id).delete()
        self.model.objects.bulk_create(
            self.model(
                project_id=project_id,
                source_record_id=relationship.source_record_id,
                target_record_id=relationship.target_record_id,
                kind=relationship.kind.value,
            )
            for relationship in relationships
        )
        return self.find(project_id)
