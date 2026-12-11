from collections.abc import Sequence
from dataclasses import dataclass
from operator import attrgetter

from wireup import injectable

from .model import GuidanceGraph, GuidanceHealthMetadata, GuidanceHealthReport
from .validators.base import GuidanceValidator


@injectable
@dataclass(frozen=True)
class GuidanceHealthService:
    validators: Sequence[GuidanceValidator]

    def check(self, graph: GuidanceGraph) -> GuidanceHealthReport:
        violations = []
        advisories = []
        for validator in sorted(self.validators, key=attrgetter("order", "name")):
            findings = validator.check(graph)
            if validator.blocking:
                violations.extend(findings)
            else:
                advisories.extend(findings)
        return GuidanceHealthReport(
            healthy=not violations,
            metadata=GuidanceHealthMetadata(
                id="guidance-graph",
                title="Guidance graph",
                description="Project-wide operating guidance integrity.",
                model="GuidanceGraph",
                path=f"projects/{graph.project_id}/guidance",
                order=0,
                children=tuple(sorted(node.guidance.id for node in graph.nodes)),
            ),
            violations=tuple(violations),
            advisories=tuple(advisories),
        )
