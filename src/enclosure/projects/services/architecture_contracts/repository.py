import json
from dataclasses import dataclass

from django.core import exceptions
from django.db import IntegrityError, transaction
from pydantic import JsonValue, TypeAdapter, ValidationError
from wireup import injectable

from ....shared.contracts.architecture import (
    ArchitectureContractCandidate,
    ArchitectureContractPublication,
    ArchitectureContractUnitContract,
    ArchitectureInventory,
    ArchitecturePublicationVersion,
)
from ... import models
from ...errors import ProjectsError


@injectable
@dataclass(frozen=True)
class ArchitectureContractRepository:
    def publish(self, candidate: ArchitectureContractCandidate) -> ArchitectureContractPublication:
        try:
            with transaction.atomic():
                project = models.Project.objects.select_for_update().get(pk=candidate.project_id)
                publication = models.ArchitectureContractPublication.objects.create(
                    project=project,
                    version=models.ArchitectureContractPublication.objects.filter(project=project).count() + 1,
                    authority=candidate.authority,
                    revision=candidate.revision,
                    schema_version=ArchitecturePublicationVersion.UNIVERSAL_V2,
                    inventory=TypeAdapter(dict[str, JsonValue]).validate_json(candidate.inventory.model_dump_json()),
                    structural_units=[
                        TypeAdapter(dict[str, JsonValue]).validate_json(unit.model_dump_json())
                        for unit in candidate.units
                    ],
                )
                return self.get(candidate.project_id, str(publication.id))
        except IntegrityError as error:
            raise ProjectsError("This architecture contract has already been published.") from error

    def get(self, project_id: str, publication_id: str) -> ArchitectureContractPublication:
        try:
            publication = models.ArchitectureContractPublication.objects.get(pk=publication_id, project_id=project_id)
        except (models.ArchitectureContractPublication.DoesNotExist, exceptions.ValidationError) as error:
            raise ProjectsError("Architecture contract publication does not exist for this project.") from error
        if publication.schema_version != ArchitecturePublicationVersion.UNIVERSAL_V2:
            raise ProjectsError(
                "This historical publication requires explicit migration. Publish a replacement with an accepted "
                "inventory and class placements, then replace the operating-contract binding."
            )
        try:
            inventory = ArchitectureInventory.model_validate_json(json.dumps(publication.inventory))
            units = TypeAdapter(tuple[ArchitectureContractUnitContract, ...]).validate_json(
                json.dumps(publication.structural_units)
            )
        except ValidationError as error:
            raise ProjectsError("Published architecture contract does not match its declared schema.") from error
        return ArchitectureContractPublication(
            id=str(publication.id),
            project_id=project_id,
            version=publication.version,
            authority=publication.authority,
            revision=publication.revision,
            inventory=inventory,
            units=units,
        )

    def current(self, project_id: str) -> ArchitectureContractPublication:
        try:
            publication = models.ArchitectureContractPublication.objects.filter(project_id=project_id).latest("version")
        except models.ArchitectureContractPublication.DoesNotExist as error:
            raise ProjectsError("The project has no published architecture contract.") from error
        return self.get(project_id, str(publication.id))
