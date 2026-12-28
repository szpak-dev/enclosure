from dataclasses import dataclass

from .......shared.contracts.evidence import EstablishedFact, UnresolvedFact


@dataclass(frozen=True)
class RuleProjectionResult:
    established: tuple[EstablishedFact, ...]
    unresolved: tuple[UnresolvedFact, ...]
