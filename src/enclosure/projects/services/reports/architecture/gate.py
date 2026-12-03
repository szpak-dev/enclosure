from dataclasses import dataclass

from wireup import injectable

from ...architecture_manifests.comparison.model import (
    ArchitectureComparisonConclusion,
)
from .model import ArchitectureHealthGateDecision


@injectable
@dataclass(frozen=True)
class ArchitectureHealthGate:
    def decide(self, conclusion: ArchitectureComparisonConclusion) -> ArchitectureHealthGateDecision:
        return {
            ArchitectureComparisonConclusion.CONFORMS: ArchitectureHealthGateDecision.CONFORMS_PASS,
            ArchitectureComparisonConclusion.DOES_NOT_CONFORM: ArchitectureHealthGateDecision.DOES_NOT_CONFORM_FAIL,
            ArchitectureComparisonConclusion.UNVERIFIED: ArchitectureHealthGateDecision.UNVERIFIED_FAIL,
        }[conclusion]
