from dataclasses import dataclass
from enum import StrEnum

from modwire.application import FactCapability
from pydantic import JsonValue

from ......shared.contracts.correspondence import (
    LanguageScope,
    ProfileApplicability,
    ProfileRevision,
    RuleReference,
    RuleRevision,
    SourceVersionKind,
    VersionConstraintKind,
)
from ..rules.projection.rule import ProjectionRule


class NominalRuleVersion(StrEnum):
    CURRENT = "4"


@dataclass(frozen=True)
class CorrespondenceRuleDefinition:
    reference: RuleReference
    version: str
    configuration: JsonValue
    capabilities: tuple[FactCapability, ...]


@dataclass(frozen=True)
class CorrespondenceRule:
    revision: RuleRevision
    capabilities: tuple[FactCapability, ...]
    projection: ProjectionRule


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
