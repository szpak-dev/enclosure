import json
from dataclasses import dataclass

from django.core import exceptions
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from pydantic import ValidationError
from wireup import injectable

from ....shared.contracts.architecture import (
    ArchitectureContractCandidate,
    ArchitectureContractPublication,
    ArchitecturePublicationContent,
    ArchitecturePublicationVersion,
)
from ....shared.contracts.explorer import ProjectConformanceOutline
from ....shared.contracts.manifest import ArchitectureContractManifest
from ....shared.contracts.operating import OperatingContractReference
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
                    structural_content=ArchitecturePublicationContent(
                        inventory=candidate.inventory, units=candidate.units
                    ).document(),
                )
                return self.get(candidate.project_id, str(publication.id))
        except IntegrityError as error:
            raise ProjectsError("This architecture contract has already been published.") from error

    def publication(
        self, query: QuerySet[models.ArchitectureContractPublication], project_id: str, publication_id: str
    ) -> models.ArchitectureContractPublication:
        try:
            publication = query.get(pk=publication_id, project_id=project_id)
        except (models.ArchitectureContractPublication.DoesNotExist, exceptions.ValidationError) as error:
            raise ProjectsError("Architecture contract publication does not exist for this project.") from error
        if publication.schema_version != ArchitecturePublicationVersion.UNIVERSAL_V2:
            raise ProjectsError(
                "This historical publication requires explicit migration. Publish a replacement with an accepted "
                "inventory and class placements, then replace the operating-contract binding."
            )
        return publication

    def outline(self, project_id: str, reference: OperatingContractReference) -> str:
        query = models.ArchitectureContractPublication.objects.only("revision", "schema_version", "conformance_outline")
        publication = self.publication(query, project_id, reference.id)
        if publication.revision != reference.revision:
            raise ProjectsError("The accepted architecture contract revision has drifted.")
        return publication.conformance_outline

    def store_outline(self, manifest: ArchitectureContractManifest, outline: ProjectConformanceOutline) -> None:
        models.ArchitectureContractPublication.objects.filter(
            project_id=manifest.project_id,
            pk=manifest.publication_id,
            revision=manifest.publication_revision,
            conformance_outline="",
        ).update(conformance_outline=outline.model_dump_json())

    def get(self, project_id: str, publication_id: str) -> ArchitectureContractPublication:
        query = models.ArchitectureContractPublication.objects.defer("conformance_outline")
        publication = self.publication(query, project_id, publication_id)
        try:
            content = ArchitecturePublicationContent.model_validate_json(json.dumps(publication.structural_content))
        except ValidationError as error:
            raise ProjectsError("Published architecture contract does not match its declared schema.") from error
        return ArchitectureContractPublication(
            id=str(publication.id),
            project_id=project_id,
            version=publication.version,
            authority=publication.authority,
            revision=publication.revision,
            inventory=content.inventory,
            units=content.units,
        )

    def current(self, project_id: str) -> ArchitectureContractPublication:
        try:
            publication = (
                models.ArchitectureContractPublication.objects.only("id")
                .filter(project_id=project_id)
                .latest("version")
            )
        except models.ArchitectureContractPublication.DoesNotExist as error:
            raise ProjectsError("The project has no published architecture contract.") from error
        return self.get(project_id, str(publication.id))
