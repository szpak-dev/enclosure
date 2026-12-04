from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from ......shared.contracts.correspondence import UnverifiedReason
from .projection.rule import ProjectionRule
from .realization.rule import RealizationRule


class DirectionalSupportKind(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class SupportedProjection:
    rule: ProjectionRule
    kind: Literal[DirectionalSupportKind.SUPPORTED] = DirectionalSupportKind.SUPPORTED


@dataclass(frozen=True)
class UnsupportedProjection:
    reason: UnverifiedReason
    kind: Literal[DirectionalSupportKind.UNSUPPORTED] = DirectionalSupportKind.UNSUPPORTED


@dataclass(frozen=True)
class ProjectionSupport:
    root: SupportedProjection | UnsupportedProjection


@dataclass(frozen=True)
class SupportedRealization:
    rule: RealizationRule
    kind: Literal[DirectionalSupportKind.SUPPORTED] = DirectionalSupportKind.SUPPORTED


@dataclass(frozen=True)
class UnsupportedRealizationRule:
    reason: UnverifiedReason
    kind: Literal[DirectionalSupportKind.UNSUPPORTED] = DirectionalSupportKind.UNSUPPORTED


@dataclass(frozen=True)
class RealizationSupport:
    root: SupportedRealization | UnsupportedRealizationRule
