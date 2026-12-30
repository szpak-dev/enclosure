from django.db import models

from ..shared.contracts.architecture import ArchitecturePublicationContent, ArchitecturePublicationVersion
from ..shared.contracts.guidance import GuidanceRelationshipKind
from ..shared.contracts.health_storage import HealthArtifactBudgetKey, HealthArtifactCollection
from ..shared.contracts.operating import OperatingContractUpdatePolicy
from ..shared.models import ShortUUIDModel


class Project(ShortUUIDModel):
    title = models.CharField(max_length=255)
    language_id = models.CharField(max_length=32)
    language_version = models.CharField(max_length=32)
    package_manager_id = models.CharField(max_length=32)
    scaffolding_id = models.CharField(max_length=22)


class WorkspaceBinding(ShortUUIDModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="workspace_bindings",
    )
    root = models.CharField(max_length=1024, unique=True)
    architecture_root = models.CharField(max_length=1024)
    revision = models.PositiveIntegerField(default=1)
    active = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("project",), condition=models.Q(active=True), name="projects_one_active_workspace"
            )
        ]


class ProjectArchitectureConfiguration(ShortUUIDModel):
    project = models.OneToOneField(
        Project,
        on_delete=models.CASCADE,
        related_name="architecture_configuration",
    )
    boundaries_yaml = models.TextField()
    shape_yaml = models.TextField()


class OperatingContract(ShortUUIDModel):
    title = models.CharField(max_length=255)
    authority = models.CharField(max_length=512, unique=True)
    provenance = models.CharField(max_length=512)


class OperatingContractRevision(ShortUUIDModel):
    contract = models.ForeignKey(
        OperatingContract,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    version = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("contract", "version"),
                name="projects_operating_contract_revision_unique",
            ),
        ]


class OperatingContractGuidance(ShortUUIDModel):
    revision = models.ForeignKey(
        OperatingContractRevision,
        on_delete=models.CASCADE,
        related_name="guidance_references",
    )
    record = models.ForeignKey(
        "records.Record",
        on_delete=models.PROTECT,
        related_name="operating_contract_references",
    )
    record_revision = models.CharField(max_length=64)
    authority = models.CharField(max_length=512)
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("revision", "record"),
                name="projects_operating_contract_guidance_unique",
            ),
            models.UniqueConstraint(
                fields=("revision", "position"),
                name="projects_operating_contract_guidance_position_unique",
            ),
        ]


class OperatingContractReference(ShortUUIDModel):
    class Kind(models.TextChoices):
        POLICY = "policy", "Policy"
        ARCHITECTURE = "architecture", "Architecture"

    revision = models.ForeignKey(
        OperatingContractRevision,
        on_delete=models.CASCADE,
        related_name="contract_references",
    )
    kind = models.CharField(max_length=32, choices=Kind)
    target_id = models.CharField(max_length=255)
    authority = models.CharField(max_length=512)
    target_revision = models.CharField(max_length=128)
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("revision", "kind", "target_id"),
                name="projects_operating_contract_reference_unique",
            ),
            models.UniqueConstraint(
                fields=("revision", "position"),
                name="projects_operating_contract_reference_position_unique",
            ),
        ]


class OperatingContractBinding(ShortUUIDModel):
    project = models.OneToOneField(
        Project,
        on_delete=models.CASCADE,
        related_name="operating_contract_binding",
    )
    bound_revision = models.ForeignKey(
        OperatingContractRevision,
        on_delete=models.PROTECT,
        related_name="bindings",
    )
    update_policy = models.CharField(
        max_length=32,
        choices=[
            (policy.value, policy.name.replace("_", " ").capitalize()) for policy in OperatingContractUpdatePolicy
        ],
    )


class GuidanceAuthority(ShortUUIDModel):
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    record = models.ForeignKey("records.Record", on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("project", "record"), name="projects_guidance_authority_unique"),
        ]


class UnverifiedGuidance(models.Model):
    record = models.OneToOneField("records.Record", primary_key=True, on_delete=models.CASCADE)


class GuidanceScope(ShortUUIDModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="guidance_scopes",
    )
    record = models.ForeignKey(
        "records.Record",
        on_delete=models.PROTECT,
        related_name="guidance_scopes",
    )
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("project", "record"),
                name="projects_guidance_scope_record_unique",
            ),
            models.UniqueConstraint(
                fields=("project", "position"),
                name="projects_guidance_scope_position_unique",
            ),
        ]


class GuidanceRelationship(ShortUUIDModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="guidance_relationships",
    )
    source_record = models.ForeignKey(
        "records.Record",
        on_delete=models.PROTECT,
        related_name="outgoing_guidance_relationships",
    )
    target_record = models.ForeignKey(
        "records.Record",
        on_delete=models.PROTECT,
        related_name="incoming_guidance_relationships",
    )
    kind = models.CharField(
        max_length=32,
        choices=[(kind.value, kind.name.capitalize()) for kind in GuidanceRelationshipKind],
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("project", "source_record", "target_record", "kind"),
                name="projects_guidance_relationship_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(kind__in=[kind.value for kind in GuidanceRelationshipKind]),
                name="projects_guidance_relationship_kind_valid",
            ),
        ]


class ArchitectureContractPublication(ShortUUIDModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="architecture_contract_publications",
    )
    version = models.PositiveIntegerField()
    authority = models.CharField(max_length=512)
    revision = models.CharField(max_length=64)

    schema_version = models.PositiveIntegerField(default=1)
    structural_content = models.JSONField(null=True)
    conformance_outline = models.TextField(db_default="", editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(schema_version__lt=ArchitecturePublicationVersion.UNIVERSAL_V2)
                | models.Q(
                    structural_content__isnull=False,
                    structural_content__has_keys=list(ArchitecturePublicationContent.model_fields),
                ),
                name="projects_arch_publication_inventory_required",
            ),
            models.UniqueConstraint(
                fields=("project", "version"),
                name="projects_arch_contract_publication_version_unique",
            ),
            models.UniqueConstraint(
                fields=("project", "revision"),
                name="projects_arch_contract_publication_revision_unique",
            ),
        ]


class ArchitectureContractUnit(ShortUUIDModel):
    publication = models.ForeignKey(
        ArchitectureContractPublication,
        on_delete=models.CASCADE,
        related_name="units",
    )
    key = models.CharField(max_length=255)
    diagram_set_id = models.CharField(max_length=22)
    source_root = models.CharField(max_length=1024)
    coverage = models.CharField(max_length=32)
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("publication", "key"),
                name="projects_arch_contract_unit_key_unique",
            ),
            models.UniqueConstraint(
                fields=("publication", "position"),
                name="projects_arch_contract_unit_position_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(coverage__in=("closed", "declared")),
                name="projects_arch_contract_unit_coverage_valid",
            ),
        ]


class ArchitectureContractDiagram(ShortUUIDModel):
    unit = models.ForeignKey(
        ArchitectureContractUnit,
        on_delete=models.CASCADE,
        related_name="diagrams",
    )
    diagram_id = models.CharField(max_length=22)
    diagram_revision = models.PositiveIntegerField()
    role = models.CharField(max_length=32)
    scope = models.CharField(max_length=32)
    kind = models.CharField(max_length=64)
    snapshot_version = models.PositiveIntegerField()
    registry_fingerprint = models.CharField(max_length=64)
    snapshot_digest = models.CharField(max_length=64)
    snapshot = models.JSONField()
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("unit", "diagram_id"),
                name="projects_arch_contract_diagram_id_unique",
            ),
            models.UniqueConstraint(
                fields=("unit", "position"),
                name="projects_arch_contract_diagram_position_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=("tree", "uml", "entity")),
                name="projects_arch_contract_diagram_role_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(scope__in=("complete", "focused", "reference")),
                name="projects_arch_contract_diagram_scope_valid",
            ),
        ]


class ArchitectureContractExclusion(ShortUUIDModel):
    unit = models.ForeignKey(
        ArchitectureContractUnit,
        on_delete=models.CASCADE,
        related_name="exclusions",
    )
    path = models.CharField(max_length=1024)
    reason = models.TextField()
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("unit", "path"),
                name="projects_arch_contract_exclusion_path_unique",
            ),
            models.UniqueConstraint(
                fields=("unit", "position"),
                name="projects_arch_contract_exclusion_position_unique",
            ),
        ]


class HealthArtifactBudget(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=HealthArtifactBudgetKey.GLOBAL)


class HealthArtifact(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    workspace = models.ForeignKey(WorkspaceBinding, on_delete=models.CASCADE)
    revision = models.CharField(max_length=64)
    inputs = models.TextField()
    report = models.TextField()
    verified_references = models.TextField(db_default="", editable=False)
    content_digest = models.CharField(max_length=64)
    byte_size = models.PositiveBigIntegerField()
    published_at = models.DateTimeField(db_index=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("project", "workspace", "revision"), name="projects_health_artifact_unique"
            ),
        ]


class HealthArtifactEntry(models.Model):
    artifact = models.ForeignKey(HealthArtifact, on_delete=models.CASCADE, related_name="entries")
    collection = models.CharField(max_length=16, choices=[(item.value, item.name) for item in HealthArtifactCollection])
    position = models.PositiveIntegerField()
    content = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("artifact", "collection", "position"), name="projects_health_artifact_entry_unique"
            ),
        ]
