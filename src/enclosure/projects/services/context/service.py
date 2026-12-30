from dataclasses import dataclass, field

from wireup import injectable

from ....shared.contracts.operating import OperatingContractBindingState, OperatingContractReferenceKind
from ..adapters.model import WorkspaceGuidance
from ..contracts.model import (
    ConfiguredOperatingContractBinding,
    UnconfiguredOperatingContractBinding,
)
from ..health.graph import GuidanceGraphService
from ..health.model import GuidanceRequirement, GuidanceRule
from ..health.validation import GuidanceHealthService
from ..receipts.model import WorkspaceAuthority, WorkspaceAuthorityKind, WorkspaceContextDiagnostic, WorkspaceReadiness
from ..receipts.service import ContextReceiptService
from ..routing.model import GuidanceRoute
from ..routing.service import WorkspaceRoutingService
from .model import WorkspaceContext


@injectable
@dataclass(frozen=True)
class WorkspaceContextService:
    routing: WorkspaceRoutingService
    receipts: ContextReceiptService
    guidance_health: GuidanceHealthService
    guidance_graphs: GuidanceGraphService
    max_optional_characters: int = field(default=4096, init=False)

    def resolve(
        self,
        project_id: str,
        root: str,
        binding: ConfiguredOperatingContractBinding | UnconfiguredOperatingContractBinding,
        task: str,
    ) -> WorkspaceContext:
        if binding.state == OperatingContractBindingState.UNCONFIGURED:
            route = GuidanceRoute(
                items=(),
                missing_mandatory_ids=(),
                omitted_optional_ids=(),
                used_optional_characters=0,
                optional_character_limit=self.max_optional_characters,
            )
            authority = WorkspaceAuthority(
                kind=WorkspaceAuthorityKind.PROJECT_OPERATING_CONTRACT,
                id=f"project:{project_id}:operating-contract",
                revision="unconfigured",
                provenance="unconfigured",
            )
            diagnostics = (
                WorkspaceContextDiagnostic(
                    code="mandatory_contract_unconfigured",
                    message="The project has no operating contract. Publish and bind one before continuing.",
                    guidance_ids=(),
                ),
            )
            return WorkspaceContext(
                project_id=project_id,
                root=root,
                readiness=WorkspaceReadiness.INCOMPLETE,
                guidance=(),
                receipt=self.receipts.build(route, authority, diagnostics, WorkspaceReadiness.INCOMPLETE),
            )

        guidance_references = tuple(
            reference
            for reference in binding.effective_revision.references
            if reference.kind == OperatingContractReferenceKind.GUIDANCE
        )
        record_ids = tuple(reference.id for reference in guidance_references)
        route = self.routing.route(
            project_id,
            guidance_references,
            task,
            self.max_optional_characters,
        )
        guidance = tuple(item.guidance for item in route.items)
        mandatory_guidance = tuple(
            item.guidance for item in route.items if item.requirement == GuidanceRequirement.MANDATORY
        )
        diagnostics = (
            *self._diagnostics(
                record_ids,
                mandatory_guidance,
                route.missing_mandatory_ids,
                {reference.id: reference.revision for reference in guidance_references},
            ),
            *self._guidance_health_diagnostics(project_id, binding),
        )
        readiness = (
            WorkspaceReadiness.CONFLICTED
            if self._has_conflict(diagnostics)
            else WorkspaceReadiness.INCOMPLETE
            if diagnostics
            else WorkspaceReadiness.READY
        )
        authority = WorkspaceAuthority(
            kind=WorkspaceAuthorityKind.PROJECT_OPERATING_CONTRACT,
            id=binding.contract.authority,
            revision=str(binding.effective_revision.version),
            provenance=binding.contract.provenance,
        )
        return WorkspaceContext(
            project_id=project_id,
            root=root,
            readiness=readiness,
            guidance=guidance,
            receipt=self.receipts.build(route, authority, diagnostics, readiness),
        )

    def _diagnostics(
        self,
        record_ids: tuple[str, ...],
        mandatory_guidance: tuple[WorkspaceGuidance, ...],
        missing_ids: tuple[str, ...],
        expected_revisions: dict[str, str],
    ) -> tuple[WorkspaceContextDiagnostic, ...]:
        diagnostics = []
        if not record_ids:
            diagnostics.append(
                WorkspaceContextDiagnostic(
                    code="mandatory_guidance_missing",
                    message=(
                        "The project has no bound guidance. Bind required guidance before treating context as ready."
                    ),
                    guidance_ids=(),
                )
            )
        if missing_ids:
            diagnostics.append(
                WorkspaceContextDiagnostic(
                    code="mandatory_guidance_unavailable",
                    message="Guidance is missing or malformed. Restore its record or bind a reviewed replacement.",
                    guidance_ids=tuple(sorted(missing_ids)),
                )
            )

        stale_ids = tuple(
            sorted(item.id for item in mandatory_guidance if item.schema_revision != item.current_schema_revision)
        )
        if stale_ids:
            diagnostics.append(
                WorkspaceContextDiagnostic(
                    code="guidance_revision_stale",
                    message=(
                        "Bound guidance uses an obsolete schema. Create a new record under the current schema, "
                        "preserve the content, tags and resources, then review, publish and bind the replacement."
                    ),
                    guidance_ids=stale_ids,
                )
            )
        changed_ids = tuple(
            sorted(
                item.id
                for item in mandatory_guidance
                if expected_revisions.get(item.id, item.revision) != item.revision
            )
        )
        if changed_ids:
            diagnostics.append(
                WorkspaceContextDiagnostic(
                    code="guidance_revision_changed",
                    message="Published operating-contract guidance has changed. Publish a new contract revision.",
                    guidance_ids=changed_ids,
                )
            )
        return tuple(diagnostics)

    def _guidance_health_diagnostics(
        self,
        project_id: str,
        binding: ConfiguredOperatingContractBinding,
    ) -> tuple[WorkspaceContextDiagnostic, ...]:
        report = self.guidance_health.check(self.guidance_graphs.build(project_id, binding))
        return tuple(
            WorkspaceContextDiagnostic(
                code=(
                    "guidance_authority_conflict"
                    if finding.rule == GuidanceRule.AUTHORITY_CONFLICT
                    else finding.rule.value
                ),
                message=finding.message,
                guidance_ids=finding.guidance_ids,
            )
            for finding in report.violations
        )

    def _has_conflict(self, diagnostics: tuple[WorkspaceContextDiagnostic, ...]) -> bool:
        return any(
            diagnostic.code in {"guidance_authority_conflict", GuidanceRule.DUPLICATE_EFFECTIVE_POLICY.value}
            for diagnostic in diagnostics
        )
