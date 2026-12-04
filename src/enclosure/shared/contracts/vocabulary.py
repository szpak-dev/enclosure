from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .universal import ModelIdentity


class PrimitiveKind(StrEnum):
    BOOLEAN = "Boolean"
    INTEGER = "Integer"
    REAL = "Real"
    STRING = "String"
    BYTES = "Bytes"


class ConstructorKind(StrEnum):
    SEQUENCE = "Sequence"
    SET = "Set"
    MAP = "Map"
    PRODUCT = "Product"


class UniversalVocabulary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: str = Field(min_length=1, description="Revision fixing the vocabulary meanings and generic arities.")
    primitives: dict[PrimitiveKind, ModelIdentity] = Field(
        description="Universal primitive identities by vocabulary key."
    )
    constructors: dict[ConstructorKind, ModelIdentity] = Field(
        description="Universal constructor identities by vocabulary key."
    )
