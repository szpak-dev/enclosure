from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.guidance import GuidanceImpact, GuidanceSource
from ....shared.contracts.operating import OperatingContractUpdatePolicy
from ....shared.siren.service import SirenConfigurationService
from ...operations import ProjectOperation
from .repository import OperatingContractRepository


@injectable
@dataclass(frozen=True)
class GuidanceImpactService:
    repository: OperatingContractRepository
    navigation: SirenConfigurationService

    def lock(self) -> None:
        self.repository.lock_guidance()

    def records(self, record_ids: tuple[str, ...]) -> GuidanceImpact:
        return self.audience(record_ids, (), ())

    def publication(self, contract_id: str, record_ids: tuple[str, ...]) -> GuidanceImpact:
        self.lock()
        return self.audience(record_ids, (contract_id,), ())

    def binding(self, project_id: str, contract_id: str) -> GuidanceImpact:
        self.lock()
        return self.audience((), (contract_id,), (project_id,))

    def audience(
        self, record_ids: tuple[str, ...], contracts: tuple[str, ...], projects: tuple[str, ...]
    ) -> GuidanceImpact:
        contract_ids = tuple(sorted(set(contracts).union(self.repository.bound_contracts(projects))))
        revisions = self.repository.affected_revisions(contract_ids, () if contracts else record_ids)
        affected = tuple(sorted(set(contract_ids).union(r.contract_id for r in revisions)))
        bindings = self.repository.affected_bindings(affected)
        owners = set(projects).union(b.project_id for b in bindings)
        records = tuple(sorted(set(record_ids).union(self.repository.referenced_records(contract_ids))))
        scopes = tuple(
            row for row in self.repository.affected_scopes(records) if not contracts or row.project_id in owners
        )
        relationships = tuple(
            row for row in self.repository.affected_relationships(records) if not contracts or row.project_id in owners
        )
        owners.update(row.project_id for row in (*scopes, *relationships))
        previous = set(self.repository.retained_projects(records)).difference(owners) if not contracts else set()
        owners.update(previous)
        effects: dict[str, list[str]] = {key: [] for key in owners}
        for owner in previous:
            effects[owner].append("Previously routed guidance · Review required even after removal")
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
            incomplete_history=not contracts and self.repository.incomplete_history(records),
            projects=tuple(
                p.model_copy(
                    update={
                        "effects": tuple(effects[p.id]),
                        "href": self.navigation.browser_target(ProjectOperation.READ, project_id=p.id),
                    }
                )
                for p in self.repository.affected_projects(tuple(sorted(owners)))
            ),
            contracts={
                contract.id: GuidanceSource(
                    label=contract.title,
                    href=self.navigation.browser_target(ProjectOperation.READ_CONTRACT, contract_id=contract.id),
                )
                for contract in self.repository.affected_contracts(affected)
            },
            revisions=revisions,
            bindings=bindings,
            scopes=scopes,
            relationships=relationships,
        )
