from dataclasses import dataclass

from django.db import transaction
from wireup import injectable

from ....shared.contracts.operating import OperatingContractBindingState, OperatingContractReferenceKind
from ... import models
from ...errors import ProjectsError
from ..adapter.outbound.records_adapter import RecordsAdapter
from ..contracts.model import ConfiguredOperatingContractBinding, UnconfiguredOperatingContractBinding
from ..routing.service import WorkspaceRoutingService
from .model import (
    GuidanceGraph,
    GuidanceNode,
    GuidanceRelationship,
    GuidanceRelationshipInput,
    GuidanceRelationshipKind,
    GuidanceRelationshipPage,
    GuidanceRequirement,
)
from .repository import GuidanceRelationshipRepository


@injectable
@dataclass(frozen=True)
class GuidanceGraphService:
    records: RecordsAdapter
    routing: WorkspaceRoutingService
    repository: GuidanceRelationshipRepository

    def find_relationships(self, project_id: str) -> tuple[GuidanceRelationship, ...]:
        return tuple(self._relationship(relationship) for relationship in self.repository.find(project_id))

    def find_relationship_page(self, project_id: str, offset: int, limit: int) -> GuidanceRelationshipPage:
        relationships = tuple(
            self._relationship(relationship) for relationship in self.repository.find_page(project_id, offset, limit)
        )
        items = relationships[:limit]
        return GuidanceRelationshipPage(
            items=items,
            has_more=len(relationships) > limit,
            next_offset=offset + len(items),
            limit=limit,
        )

    @transaction.atomic
    def replace_relationships(
        self,
        project_id: str,
        relationships: tuple[GuidanceRelationshipInput, ...],
    ) -> tuple[GuidanceRelationship, ...]:
        identities = tuple(
            (relationship.source_record_id, relationship.target_record_id, relationship.kind)
            for relationship in relationships
        )
        if len(identities) != len(set(identities)):
            raise ProjectsError("A guidance relationship cannot be declared more than once.")
        self.repository.lock_guidance()
        self.records.check_records_existence(
            tuple(
                dict.fromkeys(
                    record_id
                    for relationship in relationships
                    for record_id in (relationship.source_record_id, relationship.target_record_id)
                )
            )
        )
        return tuple(
            self._relationship(relationship) for relationship in self.repository.replace(project_id, relationships)
        )

    def build(
        self,
        project_id: str,
        binding: ConfiguredOperatingContractBinding | UnconfiguredOperatingContractBinding,
    ) -> GuidanceGraph:
        entry_point_ids = (
            ()
            if binding.state == OperatingContractBindingState.UNCONFIGURED
            else tuple(
                reference.id
                for reference in binding.effective_revision.references
                if reference.kind == OperatingContractReferenceKind.GUIDANCE
            )
        )
        supplemental_ids = tuple(
            scope.record_id for scope in self.routing.find_scopes(project_id) if scope.record_id not in entry_point_ids
        )
        effective_ids = (*entry_point_ids, *supplemental_ids)
        resolution = self.records.resolve_guidance(effective_ids)
        mandatory_ids = set(entry_point_ids)
        return GuidanceGraph(
            project_id=project_id,
            nodes=tuple(
                GuidanceNode(
                    guidance=guidance,
                    requirement=(
                        GuidanceRequirement.MANDATORY
                        if guidance.id in mandatory_ids
                        else GuidanceRequirement.SUPPLEMENTAL
                    ),
                )
                for guidance in resolution.guidance
            ),
            entry_point_ids=entry_point_ids,
            relationships=self.find_relationships(project_id),
            missing_record_ids=resolution.missing_ids,
        )

    def _relationship(self, relationship: models.GuidanceRelationship) -> GuidanceRelationship:
        return GuidanceRelationship(
            id=relationship.id,
            project_id=relationship.project_id,
            source_record_id=relationship.source_record_id,
            target_record_id=relationship.target_record_id,
            kind=GuidanceRelationshipKind(relationship.kind),
        )
