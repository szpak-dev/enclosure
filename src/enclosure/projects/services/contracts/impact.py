from dataclasses import dataclass

from wireup import injectable

from ....security.services.actors import Actor
from ....security.services.facade import SecurityService
from ....shared.contracts.guidance import GuidanceChange, GuidanceImpact, GuidancePreview
from ....shared.contracts.operating import OperatingContractUpdatePolicy
from .repository import OperatingContractRepository


@injectable
@dataclass(frozen=True)
class GuidanceImpactService:
    repository: OperatingContractRepository
    security: SecurityService

    def record(self, record_id: str) -> GuidanceImpact:
        return self.audience((record_id,), (), ())

    def publication(self, contract_id: str, record_ids: tuple[str, ...]) -> GuidanceImpact:
        return self.audience(record_ids, (contract_id,), ())

    def binding(self, project_id: str, contract_id: str) -> GuidanceImpact:
        return self.audience((), (contract_id,), (project_id,))

    def audience(
        self, record_ids: tuple[str, ...], contracts: tuple[str, ...], projects: tuple[str, ...]
    ) -> GuidanceImpact:
        self.repository.lock_guidance()
        contract_ids = tuple(sorted(set(contracts).union(self.repository.bound_contracts(projects))))
        revisions = self.repository.affected_revisions(contract_ids, () if contracts else record_ids)
        bindings = self.repository.affected_bindings(
            tuple(sorted(set(contract_ids).union(r.contract_id for r in revisions)))
        )
        owners = set(projects).union(b.project_id for b in bindings)
        records = tuple(sorted(set(record_ids).union(self.repository.referenced_records(contract_ids))))
        scopes = tuple(
            row for row in self.repository.affected_scopes(records) if not contracts or row.project_id in owners
        )
        relationships = tuple(
            row for row in self.repository.affected_relationships(records) if not contracts or row.project_id in owners
        )
        owners.update(row.project_id for row in (*scopes, *relationships))
        effects: dict[str, list[str]] = {key: [] for key in owners}
        for binding in bindings:
            version = binding.effective_revision.version
            follows = binding.update_policy == OperatingContractUpdatePolicy.FOLLOW_LATEST
            policy = "Follows latest" if follows else "Pinned"
            effect = f"{binding.contract.title} · {policy} · Revision {version}"
            if binding.project_id in projects:
                effect = f"Current binding · {effect}"
            elif not projects and binding.contract.id in contracts and follows:
                effect += f" → revision {version + 1}"
            effects[binding.project_id].append(effect)
        for scope in scopes:
            effects[scope.project_id].append(f"Guidance position {scope.position}")
        for relationship in relationships:
            effects[relationship.project_id].append(f"Relationship · {relationship.kind}")
        return GuidanceImpact(
            projects=tuple(
                p.model_copy(update={"effects": tuple(effects[p.id])})
                for p in self.repository.affected_projects(tuple(sorted(owners)))
            ),
            revisions=revisions,
            bindings=bindings,
            scopes=scopes,
            relationships=relationships,
        )

    def preview(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact) -> GuidancePreview:
        request = self.security.request_review(actor, change, impact)
        return self.security.read_review(request.request_id, actor)

    def authorize(self, actor: Actor, change: GuidanceChange, impact: GuidanceImpact, receipt: str) -> None:
        self.security.consume_review(actor, change, impact, receipt)
