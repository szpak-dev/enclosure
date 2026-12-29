from dataclasses import dataclass

from wireup import injectable

from ..routing.model import GuidanceReason, GuidanceRoute
from .model import (
    ContextBudget,
    ContextCoverage,
    ContextCoverageStatus,
    ContextOmission,
    ContextOmissionCode,
    ContextReceipt,
    ContextStopCondition,
    ReceiptItem,
    WorkspaceAuthority,
    WorkspaceContextDiagnostic,
    WorkspaceReadiness,
)


@injectable
@dataclass(frozen=True)
class ContextReceiptService:
    def build(
        self,
        route: GuidanceRoute,
        authority: WorkspaceAuthority,
        diagnostics: tuple[WorkspaceContextDiagnostic, ...],
        readiness: WorkspaceReadiness,
    ) -> ContextReceipt:
        explanations = {
            GuidanceReason.OPERATING_CONTRACT: "Required by the active project operating contract.",
            GuidanceReason.TASK_APPLICABLE: "Matched the current task through its applicability conditions.",
            GuidanceReason.PROJECT_DEFAULT: "Applies to every task in this project.",
        }
        items = tuple(
            ReceiptItem(
                record_id=item.guidance.id,
                title=item.guidance.title,
                requirement=item.requirement,
                reason=item.reason,
                explanation=explanations[item.reason],
                authority=item.guidance.authority,
                revision=item.guidance.revision,
                checks=item.guidance.checks,
            )
            for item in route.items
        )
        required_checks = []
        for item in items:
            for check in item.checks:
                if check not in required_checks:
                    required_checks.append(check)
        omissions = (
            (
                ContextOmission(
                    code=ContextOmissionCode.OPTIONAL_BUDGET_EXHAUSTED,
                    guidance_ids=route.omitted_optional_ids,
                    message=(
                        "Supplemental guidance exceeds the context budget. Use get_record and bounded reads, "
                        "or change project-local routing. Do not shorten shared records."
                    ),
                ),
            )
            if route.omitted_optional_ids
            else ()
        )
        coverage_status = ContextCoverageStatus.PARTIAL if diagnostics or omissions else ContextCoverageStatus.COMPLETE
        return ContextReceipt(
            authority=authority,
            items=items,
            required_checks=tuple(required_checks),
            budget=ContextBudget(
                used_optional_characters=route.used_optional_characters,
                optional_character_limit=route.optional_character_limit,
            ),
            coverage=ContextCoverage(
                status=coverage_status,
                selected_count=len(items),
                omitted_count=len(route.omitted_optional_ids),
                diagnostic_count=len(diagnostics),
            ),
            omissions=omissions,
            diagnostics=diagnostics,
            stop_condition=(
                ContextStopCondition.SELECTED_GUIDANCE_AND_CHECKS
                if readiness == WorkspaceReadiness.READY and coverage_status == ContextCoverageStatus.COMPLETE
                else ContextStopCondition.RESOLVE_CONTEXT_GAPS
            ),
        )
