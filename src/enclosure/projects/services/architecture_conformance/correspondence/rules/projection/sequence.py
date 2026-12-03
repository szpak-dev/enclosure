from dataclasses import dataclass

from .generic import GenericTypeProjectionRule


@dataclass(frozen=True)
class SequenceTypeProjectionRule(GenericTypeProjectionRule):
    pass
