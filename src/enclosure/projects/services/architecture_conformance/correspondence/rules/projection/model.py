from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel

from .......shared.contracts.evidence import EstablishedFact, UnresolvedFact


class RuleProjectionKind(StrEnum):
    NOT_APPLICABLE = "not_applicable"
    PROJECTED = "projected"


class RuleNotApplicable(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[RuleProjectionKind.NOT_APPLICABLE] = Field(
        default=RuleProjectionKind.NOT_APPLICABLE, description="This rule does not select the supplied source form."
    )


class RuleProjected(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[RuleProjectionKind.PROJECTED] = Field(
        default=RuleProjectionKind.PROJECTED,
        description="The rule selected this source and produced facts or unresolved requirements.",
    )
    established: tuple[EstablishedFact, ...] = Field(description="Universal facts established by this rule.")
    unresolved: tuple[UnresolvedFact, ...] = Field(description="Selected source facts that could not be established.")


class RuleProjectionResult(RootModel[Annotated[RuleNotApplicable | RuleProjected, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)
