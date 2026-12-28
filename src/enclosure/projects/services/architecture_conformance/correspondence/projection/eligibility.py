from dataclasses import dataclass

from modwire.application import (
    CapabilityCoverage,
    CapabilityStatus,
    FactCapability,
    SourceTypeKind,
    SourceTypeLimitationKind,
)
from wireup import injectable

from ......shared.contracts.correspondence import UnverifiedReason
from ......shared.contracts.evidence import FactFacet, TypeUse


@injectable
@dataclass(frozen=True)
class EvidenceEligibility:
    def required(self, facet: FactFacet) -> set[FactCapability]:
        required = {FactCapability.SYMBOLS}
        if facet in (FactFacet.PROPERTY_NAME, FactFacet.PROPERTY_TYPE):
            required.add(FactCapability.ATTRIBUTES)
        elif facet != FactFacet.DECLARATION_NAME:
            required.add(FactCapability.CALLABLES)
        if facet in (FactFacet.PARAMETERS, FactFacet.PARAMETER_TYPE):
            required.add(FactCapability.PARAMETERS)
        if facet in (FactFacet.PROPERTY_TYPE, FactFacet.PARAMETER_TYPE, FactFacet.RESULT, FactFacet.RESULT_TYPE):
            required.add(FactCapability.TYPE_REFERENCES)
        return required

    def supported(self, facet: FactFacet, capabilities: tuple[CapabilityCoverage, ...]) -> bool:
        return self.required(facet).issubset(
            item.capability
            for item in capabilities
            if item.status in (CapabilityStatus.SUPPORTED, CapabilityStatus.PARTIAL)
        )

    def limitations(
        self, use: TypeUse, capabilities: tuple[CapabilityCoverage, ...]
    ) -> tuple[UnverifiedReason, ...]:
        reasons: set[UnverifiedReason] = set()
        if not self.supported(use.reference.coordinate.facet, capabilities):
            reasons.add(UnverifiedReason.RULE_PRECONDITION_UNPROVEN)
        for limitation in use.observation.limitations:
            if limitation.node_path == use.child_path:
                reasons.add(
                    UnverifiedReason.UNRESOLVED_NOMINAL_IDENTITY
                    if limitation.reason == SourceTypeLimitationKind.UNRESOLVED_MEMBER
                    else UnverifiedReason.EXTRACTION_UNSUPPORTED
                )
        kind = use.node().form.kind
        if kind == SourceTypeKind.ABSENT:
            reasons.add(UnverifiedReason.TYPE_NOT_OBSERVED)
        elif kind == SourceTypeKind.IMPORTED_MEMBER:
            reasons.add(UnverifiedReason.UNRESOLVED_NOMINAL_IDENTITY)
        elif kind in (
            SourceTypeKind.INTERSECTION,
            SourceTypeKind.WILDCARD,
            SourceTypeKind.NULLABLE,
            SourceTypeKind.UNSUPPORTED,
        ):
            reasons.add(UnverifiedReason.UNSUPPORTED_SOURCE_FORM)
        return tuple(sorted(reasons))
