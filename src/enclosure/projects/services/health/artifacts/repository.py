import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from pydantic import TypeAdapter, ValidationError
from wireup import injectable

from .....shared.contracts.assertions import ArchitectureAssertionReference
from .....shared.contracts.comparison import AssertionStatus
from .....shared.contracts.health_storage import HealthArtifactBudgetKey, HealthArtifactCollection
from .... import models
from ....errors import HealthArtifactConflict, HealthArtifactTooLarge, HealthArtifactUnavailable, ProjectsError
from ...workspaces.repository import WorkspaceRepository
from .model import HealthArtifact, HealthArtifactInputs, StoredHealthArtifact, StoredHealthPage


@injectable
@dataclass(frozen=True)
class HealthArtifactRepository:
    workspaces: WorkspaceRepository

    def publish(self, artifact: HealthArtifact) -> None:
        report = artifact.report
        collections = {
            HealthArtifactCollection.FINDINGS: tuple(item.model_dump_json() for item in report.comparison.findings),
            HealthArtifactCollection.RECEIPTS: tuple(item.model_dump_json() for item in report.comparison.receipts),
            HealthArtifactCollection.EVIDENCE: tuple(item.model_dump_json() for item in artifact.evidence),
            HealthArtifactCollection.FAILURES: tuple(item.model_dump_json() for item in report.failures),
            HealthArtifactCollection.ADVISORIES: tuple(item.model_dump_json() for item in report.advisories),
            HealthArtifactCollection.OMISSIONS: tuple(
                item.model_dump_json() for item in report.comparison.scope.omitted_assertions
            ),
        }
        verified = tuple(
            dict.fromkeys(
                receipt.assertion_reference
                for receipt in report.comparison.receipts
                if receipt.status == AssertionStatus.VERIFIED
            )
        )
        references = TypeAdapter(tuple[ArchitectureAssertionReference, ...]).dump_json(verified)
        inputs = HealthArtifactInputs(
            evaluation=artifact.evaluation, source_revision=artifact.source_revision
        ).model_dump_json()
        header = report.model_dump_json(
            exclude={
                HealthArtifactCollection.FAILURES: True,
                HealthArtifactCollection.ADVISORIES: True,
                "comparison": {
                    HealthArtifactCollection.FINDINGS: True,
                    HealthArtifactCollection.RECEIPTS: True,
                    "scope": {"omitted_assertions"},
                },
            }
        )
        content = json.dumps((inputs, header, collections), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        content_digest = sha256(content.encode()).hexdigest()
        byte_size = (
            len(inputs.encode())
            + len(header.encode())
            + len(references)
            + sum(len(item.encode()) for items in collections.values() for item in items)
        )
        budget = settings.PROJECT_HEALTH_CACHE_MAX_BYTES
        if byte_size > budget:
            raise HealthArtifactTooLarge("The complete health result exceeds its storage budget; no result was stored.")
        now = timezone.now()
        expires_at = now + timedelta(seconds=settings.PROJECT_HEALTH_CACHE_TTL_SECONDS)
        with transaction.atomic():
            models.HealthArtifactBudget.objects.get_or_create(pk=HealthArtifactBudgetKey.GLOBAL)
            models.HealthArtifactBudget.objects.select_for_update().get(pk=HealthArtifactBudgetKey.GLOBAL)
            models.HealthArtifact.objects.filter(expires_at__lte=now).delete()
            existing = models.HealthArtifact.objects.filter(
                project_id=artifact.evaluation.project.id,
                workspace_id=artifact.evaluation.workspace.id,
                revision=report.revision,
            ).first()
            if existing is not None:
                if existing.content_digest != content_digest:
                    raise HealthArtifactConflict("A stored health revision conflicts with the completed result.")
            used = models.HealthArtifact.objects.aggregate(total=Sum("byte_size", default=0))["total"]
            evicted: list[int] = []
            required = byte_size if existing is None else 0
            if used + required > budget:
                candidates = (
                    models.HealthArtifact.objects.exclude(
                        project_id=artifact.evaluation.project.id,
                        workspace_id=artifact.evaluation.workspace.id,
                        revision=report.revision,
                    )
                    .order_by("published_at", "pk")
                    .only("id", "byte_size")
                )
                for candidate in candidates.iterator():
                    evicted.append(candidate.pk)
                    used -= candidate.byte_size
                    if used + required <= budget:
                        break
                models.HealthArtifact.objects.filter(pk__in=evicted).delete()
            self.workspaces.activate(artifact.evaluation.project.id, artifact.evaluation.workspace.id)
            if existing is not None:
                existing.published_at = now
                existing.expires_at = expires_at
                existing.save(update_fields=("published_at", "expires_at"))
                return
            stored = models.HealthArtifact.objects.create(
                project_id=artifact.evaluation.project.id,
                workspace_id=artifact.evaluation.workspace.id,
                revision=report.revision,
                inputs=inputs,
                report=header,
                verified_references=references.decode(),
                content_digest=content_digest,
                byte_size=byte_size,
                published_at=now,
                expires_at=expires_at,
            )
            models.HealthArtifactEntry.objects.bulk_create(
                models.HealthArtifactEntry(artifact=stored, collection=collection, position=position, content=item)
                for collection, items in collections.items()
                for position, item in enumerate(items)
            )

    @transaction.atomic
    def confirm(self, artifact: StoredHealthArtifact) -> datetime:
        models.HealthArtifactBudget.objects.select_for_update().get(pk=HealthArtifactBudgetKey.GLOBAL)
        now = timezone.now()
        if not models.HealthArtifact.objects.filter(pk=artifact.id, expires_at__gt=now).update(published_at=now):
            raise HealthArtifactUnavailable("The workspace check expired during verification.")
        self.workspaces.activate(artifact.evaluation.project.id, artifact.evaluation.workspace.id)
        return now

    def get(self, project_id: str, workspace_id: str, revision: str) -> StoredHealthArtifact:
        try:
            stored = models.HealthArtifact.objects.only("id", "revision", "inputs", "expires_at").get(
                project_id=project_id, workspace_id=workspace_id, revision=revision
            )
        except models.HealthArtifact.DoesNotExist as error:
            raise HealthArtifactUnavailable(
                "The health result is unavailable; run a new explicit health check."
            ) from error
        if stored.expires_at <= timezone.now():
            raise HealthArtifactUnavailable("The health result expired; run a new explicit health check.")
        try:
            inputs = HealthArtifactInputs.model_validate_json(stored.inputs)
        except ValidationError as error:
            raise HealthArtifactUnavailable("Stored health inputs cannot be read; run a new health check.") from error
        return StoredHealthArtifact(
            id=stored.pk, revision=stored.revision, evaluation=inputs.evaluation, source_revision=inputs.source_revision
        )

    def read(
        self, artifact: StoredHealthArtifact, collection: HealthArtifactCollection, offset: int, limit: int
    ) -> StoredHealthPage:
        with transaction.atomic():
            try:
                stored = models.HealthArtifact.objects.select_for_update().only("id", "expires_at").get(pk=artifact.id)
            except models.HealthArtifact.DoesNotExist as error:
                raise HealthArtifactUnavailable("The health result was evicted; run a new health check.") from error
            if stored.expires_at <= timezone.now():
                raise HealthArtifactUnavailable("The health result expired; run a new health check.")
            entries = stored.entries.filter(collection=collection)
            total = entries.count()
            if offset > total:
                raise ProjectsError("Health page offset exceeds the stored collection size.")
            items = tuple(
                entries.filter(position__gte=offset, position__lt=offset + limit)
                .order_by("position")
                .values_list("content", flat=True)
            )
        next_offset = offset + len(items)
        return StoredHealthPage(
            revision=artifact.revision,
            offset=offset,
            limit=limit,
            total=total,
            items=items,
            has_more=next_offset < total,
            next_offset=next_offset,
        )
