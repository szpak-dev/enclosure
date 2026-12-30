import json
from dataclasses import dataclass
from hashlib import sha256

from django.db import transaction
from wireup import injectable

from ....shared.contracts.actor import Actor
from ....shared.contracts.guidance import AffectedBinding, GuidanceChange, GuidanceOperation, GuidanceSource
from ....shared.contracts.operating import OperatingContractBindingState, OperatingContractReferenceKind
from ... import models
from ...errors import ProjectsError
from ..adapter.outbound.approval_adapter import ApprovalAdapter
from ..adapter.outbound.records_adapter import RecordsAdapter
from ..adapters.model import WorkspaceGuidance
from .impact import GuidanceImpactService
from .model import (
    ConfiguredOperatingContractBinding,
    GuidanceSourceAction,
    OperatingContract,
    OperatingContractReference,
    OperatingContractRevision,
    OperatingContractUpdatePolicy,
    UnconfiguredOperatingContractBinding,
)
from .repository import OperatingContractRepository


@injectable
@dataclass(frozen=True)
class OperatingContractsService:
    records: RecordsAdapter
    repository: OperatingContractRepository
    impact: GuidanceImpactService
    approvals: ApprovalAdapter

    def create(self, title: str, authority: str, provenance: str) -> OperatingContract:
        if not title.strip() or not authority.strip() or not provenance.strip():
            raise ProjectsError("Operating contract title, authority, and provenance are required.")
        return self._contract(self.repository.create(title, authority, provenance))

    def get(self, contract_id: str) -> OperatingContract:
        return self._contract(self.repository.get_contract(contract_id))

    @transaction.atomic
    def publish(
        self,
        contract_id: str,
        record_ids: tuple[str, ...],
        references: tuple[OperatingContractReference, ...],
        actor: Actor,
        receipt: str,
    ) -> OperatingContractRevision:
        impact = self.impact.publication(contract_id, record_ids)
        contract, change, combined = self.publication(contract_id, record_ids, references)
        self.approvals.authorize(actor, change, impact, receipt)
        return self._revision(self.repository.create_revision(contract, combined))

    def publication_change(
        self,
        contract_id: str,
        record_ids: tuple[str, ...],
        references: tuple[OperatingContractReference, ...],
    ) -> GuidanceChange:
        _, change, _ = self.publication(contract_id, record_ids, references)
        return change

    def publication(
        self,
        contract_id: str,
        record_ids: tuple[str, ...],
        references: tuple[OperatingContractReference, ...],
    ) -> tuple[models.OperatingContract, GuidanceChange, tuple[OperatingContractReference, ...]]:
        if not record_ids:
            raise ProjectsError("An operating contract revision requires mandatory guidance.")
        if any(reference.kind == OperatingContractReferenceKind.GUIDANCE for reference in references):
            raise ProjectsError("Guidance references must be published through record identifiers.")
        guidance, resolved = self.guidance_references(record_ids)
        combined = (*guidance, *references)
        identities = tuple((reference.kind, reference.id) for reference in references)
        if len(identities) != len(set(identities)):
            raise ProjectsError("An operating contract revision cannot contain duplicate references.")
        if any(
            not reference.id.strip() or not reference.authority.strip() or not reference.revision.strip()
            for reference in combined
        ):
            raise ProjectsError("Operating contract references require identity, authority, and revision.")

        contract = self.repository.get_contract(contract_id)
        previous = self.repository.latest_references(contract_id)
        changes, sources = self.review_sources(previous, combined, resolved)
        return (
            contract,
            GuidanceChange(
                operation=GuidanceOperation.PUBLISH,
                target=contract_id,
                previous_references=previous,
                references=combined,
                sources=sources,
                payload_digest=sha256(
                    json.dumps([item.model_dump(mode="json") for item in combined], sort_keys=True).encode()
                ).hexdigest(),
                differences=(f"Publish the next revision of {contract.title}", *changes),
            ),
            combined,
        )

    def review_sources(
        self,
        previous: tuple[OperatingContractReference, ...],
        proposed: tuple[OperatingContractReference, ...],
        resolved: tuple[WorkspaceGuidance, ...],
    ) -> tuple[tuple[str, ...], tuple[GuidanceSource, ...]]:
        prior = {(ref.kind, ref.id): ref for ref in previous}
        selected = {(ref.kind, ref.id): ref for ref in proposed}
        removed = tuple((index, ref) for index, ref in enumerate(previous, 1) if (ref.kind, ref.id) not in selected)
        missing = tuple(ref.id for _, ref in removed if ref.kind == OperatingContractReferenceKind.GUIDANCE)
        existing = self.records.resolve_guidance(missing)
        by_id = {item.id: item for item in (*resolved, *existing.guidance)}
        differences: list[str] = []
        sources: list[GuidanceSource] = []
        for index, ref in (*removed, *enumerate(proposed, 1)):
            key = ref.kind, ref.id
            if key not in selected:
                action = GuidanceSourceAction.REMOVE
            elif key not in prior:
                action = GuidanceSourceAction.ADD
            elif prior[key] != ref:
                action = GuidanceSourceAction.UPDATE
            else:
                action = GuidanceSourceAction.KEEP
            if ref.kind == OperatingContractReferenceKind.GUIDANCE:
                item = by_id.get(ref.id)
                if item:
                    version = (
                        f"Saved version {item.record_version}"
                        if ref.revision == item.revision
                        else "Earlier published content"
                    )
                    label = f"{action.value} {item.title} · {version}"
                    source = self.records.guidance_source(ref.id, label)
                elif action == GuidanceSourceAction.REMOVE:
                    source = self.records.removed_source(ref.id)
                else:
                    raise ProjectsError("Guidance is unavailable for review. Restore its record before proceeding.")
                sources.append(source)
                differences.append(source.label)
            else:
                if action == GuidanceSourceAction.REMOVE:
                    position = f"Current reference {index}"
                else:
                    position = f"Proposed reference {index}"
                identity = (
                    self.repository.architecture_label(ref)
                    if ref.kind == OperatingContractReferenceKind.ARCHITECTURE
                    else f"{ref.authority} · Revision {ref.revision}"
                )
                differences.append(f"{action.value} {ref.kind.value} · {identity} · {position}")
        return tuple(differences), tuple(sources)

    def binding_change(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        policy: OperatingContractUpdatePolicy,
    ) -> GuidanceChange:
        _, change = self.binding(project_id, contract_id, version, policy)
        return change

    def binding(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        policy: OperatingContractUpdatePolicy,
    ) -> tuple[models.OperatingContractRevision, GuidanceChange]:
        revision = self.repository.get_revision(contract_id, version)
        configured = self.repository.configured(
            models.OperatingContractBinding(
                project_id=project_id,
                bound_revision=revision,
                update_policy=policy,
            )
        )
        proposed = AffectedBinding.model_validate(configured, from_attributes=True)
        binding = self.get_binding(project_id)
        previous = (
            binding.effective_revision.references if binding.state == OperatingContractBindingState.CONFIGURED else ()
        )
        references = configured.effective_revision.references
        ids = tuple(ref.id for ref in references if ref.kind == OperatingContractReferenceKind.GUIDANCE)
        changes, sources = self.review_sources(previous, references, self.records.resolve_guidance(ids).guidance)
        return revision, GuidanceChange(
            operation=policy,
            target=project_id,
            proposed_bindings=(proposed,),
            previous_references=previous,
            references=references,
            sources=sources,
            payload_digest=sha256(configured.model_dump_json().encode()).hexdigest(),
            differences=(
                f"Bind {self.repository.project_title(project_id)} to {revision.contract.title} "
                f"at revision {version} ({policy.value}).",
                f"Effective revision {configured.effective_revision.version}.",
                *changes,
            ),
        )

    def get_revision(self, contract_id: str, version: int) -> OperatingContractRevision:
        return self._revision(self.repository.get_revision(contract_id, version))

    def authorized_binding(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        update_policy: OperatingContractUpdatePolicy,
        actor: Actor,
        receipt: str,
    ) -> models.OperatingContractRevision:
        impact = self.impact.binding(project_id, contract_id)
        revision, change = self.binding(project_id, contract_id, version, update_policy)
        self.approvals.authorize(actor, change, impact, receipt)
        return revision

    @transaction.atomic
    def bind(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        update_policy: OperatingContractUpdatePolicy,
        actor: Actor,
        receipt: str,
    ) -> ConfiguredOperatingContractBinding:
        revision = self.authorized_binding(project_id, contract_id, version, update_policy, actor, receipt)
        self.repository.create_binding(project_id, revision, update_policy)
        return self._configured_binding(project_id)

    @transaction.atomic
    def replace_binding(
        self,
        project_id: str,
        contract_id: str,
        version: int,
        update_policy: OperatingContractUpdatePolicy,
        actor: Actor,
        receipt: str,
    ) -> ConfiguredOperatingContractBinding:
        revision = self.authorized_binding(project_id, contract_id, version, update_policy, actor, receipt)
        self.repository.replace_binding(project_id, revision, update_policy)
        return self._configured_binding(project_id)

    def get_binding(
        self,
        project_id: str,
    ) -> ConfiguredOperatingContractBinding | UnconfiguredOperatingContractBinding:
        if not self.repository.has_binding(project_id):
            return UnconfiguredOperatingContractBinding(project_id=project_id)
        return self._configured_binding(project_id)

    def prepare_bootstrap(self, record_ids: tuple[str, ...]) -> tuple[OperatingContractReference, ...]:
        if record_ids:
            self.repository.lock_guidance()
        guidance, _ = self.guidance_references(record_ids)
        return guidance

    def guidance_references(
        self,
        record_ids: tuple[str, ...],
    ) -> tuple[tuple[OperatingContractReference, ...], tuple[WorkspaceGuidance, ...]]:
        if not record_ids:
            return (), ()
        if len(record_ids) != len(set(record_ids)):
            raise ProjectsError("An operating contract revision cannot reference guidance more than once.")
        resolution = self.records.resolve_guidance(record_ids)
        if resolution.missing_ids:
            raise ProjectsError("Operating contract guidance must reference existing records.")
        return tuple(
            OperatingContractReference(
                kind=OperatingContractReferenceKind.GUIDANCE,
                id=item.id,
                authority=item.authority,
                revision=item.revision,
            )
            for item in resolution.guidance
        ), resolution.guidance

    @transaction.atomic
    def bootstrap(
        self,
        project_id: str,
        references: tuple[OperatingContractReference, ...],
    ) -> ConfiguredOperatingContractBinding | UnconfiguredOperatingContractBinding:
        if not references:
            return UnconfiguredOperatingContractBinding(project_id=project_id)
        contract = self.create(
            title="Project operating contract",
            authority=f"project:{project_id}:operating-contract",
            provenance="project-registration",
        )
        revision = self._revision(
            self.repository.create_revision(
                self.repository.get_contract(contract.id),
                references,
            )
        )
        self.repository.create_binding(
            project_id,
            self.repository.get_revision(contract.id, revision.version),
            OperatingContractUpdatePolicy.FOLLOW_LATEST,
        )
        return self._configured_binding(project_id)

    def _configured_binding(self, project_id: str) -> ConfiguredOperatingContractBinding:
        return self.repository.configured(self.repository.get_binding(project_id))

    def _contract(self, contract: models.OperatingContract) -> OperatingContract:
        return self.repository.contract(contract)

    def _revision(self, revision: models.OperatingContractRevision) -> OperatingContractRevision:
        return self.repository.revision(revision)
