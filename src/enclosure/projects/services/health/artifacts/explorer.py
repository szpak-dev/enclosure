from dataclasses import dataclass

from django.db import transaction
from django.db.models import JSONField
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast
from django.utils import timezone
from pydantic import TypeAdapter
from wireup import injectable

from .....shared.contracts.assertions import ArchitectureAssertionReference
from .....shared.contracts.comparison import AssertionStatus, OmittedAssertion
from .....shared.contracts.explorer import ExplorerFinding, WorkspaceConformanceResult
from .....shared.contracts.health_storage import HealthArtifactCollection
from .... import models


@injectable
@dataclass(frozen=True)
class WorkspaceCheckReader:
    @transaction.atomic
    def latest(
        self, project_id: str, workspace_id: str, revision: str | None = None
    ) -> WorkspaceConformanceResult | None:
        candidates = models.HealthArtifact.objects.filter(
            project_id=project_id, workspace_id=workspace_id, expires_at__gt=timezone.now()
        )
        if revision is not None:
            candidates = candidates.filter(revision=revision)
        stored = (
            candidates.select_for_update()
            .annotate(
                manifest_digest=KeyTextTransform(
                    "manifest_digest", KeyTransform("inputs", KeyTransform("comparison", Cast("report", JSONField())))
                )
            )
            .order_by("-published_at", "-pk")
            .values("pk", "revision", "published_at", "manifest_digest", "verified_references")
            .first()
        )
        if stored is None:
            return None
        entries = models.HealthArtifactEntry.objects.filter(artifact_id=stored["pk"]).order_by("position")
        if stored["verified_references"]:
            verified = TypeAdapter(tuple[ArchitectureAssertionReference, ...]).validate_json(
                stored["verified_references"]
            )
        else:
            receipts = (
                entries.filter(collection=HealthArtifactCollection.RECEIPTS)
                .annotate(receipt=Cast("content", JSONField()))
                .filter(receipt__status=AssertionStatus.VERIFIED)
                .values_list(KeyTransform("assertion_reference", "receipt"), flat=True)
            )
            verified = tuple(dict.fromkeys(ArchitectureAssertionReference.model_validate(item) for item in receipts))
        findings = entries.filter(collection=HealthArtifactCollection.FINDINGS).values_list("content", flat=True)
        omissions = entries.filter(collection=HealthArtifactCollection.OMISSIONS).values_list("content", flat=True)
        return WorkspaceConformanceResult(
            checked_at=stored["published_at"],
            revision=stored["revision"],
            manifest_digest=stored["manifest_digest"],
            notices=tuple(ExplorerFinding.model_validate_json(item) for item in findings),
            verified=verified,
            omissions=tuple(OmittedAssertion.model_validate_json(item) for item in omissions),
        )
