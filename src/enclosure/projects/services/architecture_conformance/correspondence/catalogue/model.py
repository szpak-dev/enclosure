from dataclasses import dataclass
from enum import StrEnum

from modwire.application import FactCapability
from pydantic import JsonValue

from ......shared.contracts.correspondence import (
    LanguageScope,
    MappingFidelity,
    ProfileApplicability,
    ProfileRevision,
    RoundTripGuarantee,
    RuleReference,
    RuleRevision,
    SourceRepresentation,
    SourceVersionKind,
    VersionConstraintKind,
)
from ..rules.model import ProjectionSupport, RealizationSupport


class NominalRuleVersion(StrEnum):
    CURRENT = "3"


@dataclass(frozen=True)
class CorrespondenceRuleDefinition:
    reference: RuleReference
    version: str
    configuration: JsonValue
    source: SourceRepresentation
    capabilities: tuple[FactCapability, ...]
    projection_fidelity: MappingFidelity
    realization_fidelity: MappingFidelity
    round_trip: RoundTripGuarantee


@dataclass(frozen=True)
class CorrespondenceRule:
    revision: RuleRevision
    capabilities: tuple[FactCapability, ...]
    projection: ProjectionSupport
    realization: RealizationSupport
    projection_fidelity: MappingFidelity
    realization_fidelity: MappingFidelity
    round_trip: RoundTripGuarantee


@dataclass(frozen=True)
class CorrespondenceProfile:
    revision: ProfileRevision
    language: str
    applicability: ProfileApplicability
    rules: tuple[CorrespondenceRule, ...]

    def applicable(self, scope: LanguageScope) -> bool:
        if self.language != scope.language:
            return False
        for constraint, observed in (
            (self.applicability.versions.root, scope.language_version.root),
            (self.applicability.dialects.root, scope.dialect.root),
        ):
            if constraint.kind == VersionConstraintKind.SUPPORTEDVERSIONS:
                if observed.kind != SourceVersionKind.KNOWNSOURCEVERSION or observed.value not in constraint.values:
                    return False
        return True
