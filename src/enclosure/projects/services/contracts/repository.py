from dataclasses import dataclass, field

from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from wireup import injectable

from ....shared.contracts.guidance import (
    AffectedBinding,
    AffectedContract,
    AffectedProject,
    AffectedRelationship,
    AffectedRevision,
    AffectedScope,
)
from ....shared.contracts.operating import OperatingContractReferenceKind, OperatingContractUpdatePolicy
from ... import models
from ...errors import ProjectsError
from .model import (
    ConfiguredOperatingContractBinding,
    OperatingContract,
    OperatingContractReference,
    OperatingContractRevision,
)


@injectable
@dataclass
class OperatingContractRepository:
    model: type[models.OperatingContract] = field(default=models.OperatingContract, init=False)

    def create(self, title: str, authority: str, provenance: str) -> models.OperatingContract:
        try:
            with transaction.atomic():
                return self.model.objects.create(
                    title=title,
                    authority=authority,
                    provenance=provenance,
                )
        except IntegrityError as error:
            raise ProjectsError("An operating contract with this authority already exists.") from error

    def get_contract(self, contract_id: str) -> models.OperatingContract:
        return self.model.objects.get(pk=contract_id)

    @transaction.atomic
    def create_revision(
        self,
        contract: models.OperatingContract,
        references: tuple[OperatingContractReference, ...],
    ) -> models.OperatingContractRevision:
        locked_contract = self.model.objects.select_for_update().get(pk=contract.id)
        current = locked_contract.revisions.order_by("-version").first()
        version = 1 if current is None else current.version + 1
        revision = models.OperatingContractRevision.objects.create(
            contract=locked_contract,
            version=version,
        )
        guidance = []
        external = []
        for position, reference in enumerate(references):
            if reference.kind == OperatingContractReferenceKind.GUIDANCE:
                guidance.append(
                    models.OperatingContractGuidance(
                        revision=revision,
                        record_id=reference.id,
                        record_revision=reference.revision,
                        authority=reference.authority,
                        position=position,
                    )
                )
                continue
            external.append(
                models.OperatingContractReference(
                    revision=revision,
                    kind=reference.kind,
                    target_id=reference.id,
                    authority=reference.authority,
                    target_revision=reference.revision,
                    position=position,
                )
            )
        models.OperatingContractGuidance.objects.bulk_create(guidance)
        models.OperatingContractReference.objects.bulk_create(external)
        return self.get_revision(locked_contract.id, version)

    def get_revision(self, contract_id: str, version: int) -> models.OperatingContractRevision:
        return self._revisions().get(contract_id=contract_id, version=version)

    def latest_references(self, contract_id: str) -> tuple[OperatingContractReference, ...]:
        latest = self._revisions().filter(contract_id=contract_id).order_by("-version").first()
        return () if latest is None else self.revision(latest).references

    def project_title(self, project_id: str) -> str:
        return models.Project.objects.values_list("title", flat=True).get(pk=project_id)

    def get_latest_revision(self, contract_id: str) -> models.OperatingContractRevision:
        return self._revisions().filter(contract_id=contract_id).latest("version")

    def create_binding(
        self,
        project_id: str,
        revision: models.OperatingContractRevision,
        update_policy: str,
    ) -> models.OperatingContractBinding:
        try:
            with transaction.atomic():
                return models.OperatingContractBinding.objects.create(
                    project_id=project_id,
                    bound_revision=revision,
                    update_policy=update_policy,
                )
        except IntegrityError as error:
            raise ProjectsError(
                "The project already has an operating contract. Replace its binding explicitly."
            ) from error

    def replace_binding(
        self,
        project_id: str,
        revision: models.OperatingContractRevision,
        update_policy: str,
    ) -> models.OperatingContractBinding:
        binding = self.get_binding(project_id)
        binding.bound_revision = revision
        binding.update_policy = update_policy
        binding.save(update_fields=("bound_revision", "update_policy"))
        return self.get_binding(project_id)

    def has_binding(self, project_id: str) -> bool:
        return models.OperatingContractBinding.objects.filter(project_id=project_id).exists()

    def get_binding(self, project_id: str) -> models.OperatingContractBinding:
        return models.OperatingContractBinding.objects.select_related(
            "project",
            "bound_revision__contract",
        ).get(project_id=project_id)

    def _revisions(self):
        return models.OperatingContractRevision.objects.select_related("contract").prefetch_related(
            "guidance_references",
            "contract_references",
        )

    def contract(self, contract: models.OperatingContract) -> OperatingContract:
        return OperatingContract(
            id=contract.id,
            title=contract.title,
            authority=contract.authority,
            provenance=contract.provenance,
        )

    def revision(self, revision: models.OperatingContractRevision) -> OperatingContractRevision:
        references = [
            (
                item.position,
                OperatingContractReference(
                    kind=OperatingContractReferenceKind.GUIDANCE,
                    id=item.record_id,
                    authority=item.authority,
                    revision=item.record_revision,
                ),
            )
            for item in revision.guidance_references.all()
        ]
        references.extend(
            (
                item.position,
                OperatingContractReference(
                    kind=item.kind,
                    id=item.target_id,
                    authority=item.authority,
                    revision=item.target_revision,
                ),
            )
            for item in revision.contract_references.all()
        )
        return OperatingContractRevision(
            id=revision.id,
            contract_id=revision.contract_id,
            version=revision.version,
            references=tuple(reference for _, reference in sorted(references, key=lambda item: item[0])),
        )

    def lock_guidance(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext('enclosure.guidance'))")

    def configured(self, binding: models.OperatingContractBinding) -> ConfiguredOperatingContractBinding:
        bound = binding.bound_revision
        effective = (
            bound
            if binding.update_policy == OperatingContractUpdatePolicy.PINNED
            else self.get_latest_revision(bound.contract_id)
        )
        return ConfiguredOperatingContractBinding(
            project_id=binding.project_id,
            contract=self.contract(bound.contract),
            update_policy=binding.update_policy,
            bound_revision=bound.version,
            effective_revision=self.revision(effective),
        )

    def bound_contracts(self, project_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(
            models.OperatingContractBinding.objects.filter(project_id__in=project_ids).values_list(
                "bound_revision__contract_id", flat=True
            )
        )

    def referenced_records(self, contract_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(
            models.OperatingContractGuidance.objects.filter(revision__contract_id__in=contract_ids)
            .values_list("record_id", flat=True)
            .distinct()
        )

    def affected_revisions(
        self, contract_ids: tuple[str, ...], record_ids: tuple[str, ...]
    ) -> tuple[AffectedRevision, ...]:
        return tuple(
            AffectedRevision.model_validate(row, from_attributes=True)
            for row in models.OperatingContractRevision.objects.filter(
                Q(contract_id__in=contract_ids) | Q(guidance_references__record_id__in=record_ids)
            )
            .distinct()
            .order_by("contract_id", "version")
        )

    def affected_bindings(self, contract_ids: tuple[str, ...]) -> tuple[AffectedBinding, ...]:
        return tuple(
            AffectedBinding.model_validate(self.configured(row), from_attributes=True)
            for row in models.OperatingContractBinding.objects.filter(bound_revision__contract_id__in=contract_ids)
            .select_related("bound_revision__contract")
            .order_by("project_id")
        )

    def retain_authority(self, project_id: str, record_ids: set[str]) -> None:
        models.GuidanceAuthority.objects.bulk_create(
            (models.GuidanceAuthority(project_id=project_id, record_id=key) for key in sorted(record_ids)),
            ignore_conflicts=True,
        )

    def incomplete_history(self, record_ids: tuple[str, ...]) -> bool:
        return models.UnverifiedGuidance.objects.filter(record_id__in=record_ids).exists()

    def retained_projects(self, record_ids: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(
            models.GuidanceAuthority.objects.filter(record_id__in=record_ids)
            .values_list("project_id", flat=True)
            .distinct()
        )

    def affected_scopes(self, record_ids: tuple[str, ...]) -> tuple[AffectedScope, ...]:
        rows = models.GuidanceScope.objects.filter(record_id__in=record_ids)
        return tuple(
            AffectedScope.model_validate(row, from_attributes=True) for row in rows.order_by("project_id", "position")
        )

    def affected_relationships(self, record_ids: tuple[str, ...]) -> tuple[AffectedRelationship, ...]:
        rows = models.GuidanceRelationship.objects.filter(
            Q(source_record_id__in=record_ids) | Q(target_record_id__in=record_ids)
        )
        return tuple(AffectedRelationship.model_validate(row, from_attributes=True) for row in rows.order_by("id"))

    def affected_contracts(self, contract_ids: tuple[str, ...]) -> tuple[AffectedContract, ...]:
        return tuple(
            AffectedContract.model_validate(row, from_attributes=True)
            for row in self.model.objects.filter(id__in=contract_ids).order_by("id")
        )

    def affected_projects(self, project_ids: tuple[str, ...]) -> tuple[AffectedProject, ...]:
        return tuple(
            AffectedProject(
                id=row.id,
                title=row.title,
                workspaces=tuple(sorted(workspace.root for workspace in row.workspace_bindings.all())),
            )
            for row in models.Project.objects.filter(id__in=project_ids)
            .prefetch_related("workspace_bindings")
            .order_by("id")
        )

    def architecture_label(self, reference: OperatingContractReference) -> str:
        publication = (
            models.ArchitectureContractPublication.objects.filter(
                pk=reference.id, authority=reference.authority, revision=reference.revision
            )
            .values_list("project__title", "version")
            .first()
        )
        if publication:
            title, version = publication
            return f"{title} · Revision {version}"
        return f"{reference.authority} · Revision {reference.revision}"
