from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from .universal import ModelIdentity, TypeReference, UniversalNamespace


class VocabularyRevision(StrEnum):
    V1 = "v1"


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
    CHOICE = "Choice"

    @property
    def identity(self) -> ModelIdentity:
        return ModelIdentity(namespace=UniversalNamespace.CORE, key=self.value)

    def reference(self, arguments: tuple[TypeReference, ...]) -> TypeReference:
        identity = self.identity
        if self == ConstructorKind.CHOICE:
            alternatives = {
                variant
                for argument in arguments
                for variant in (argument.arguments if argument.declaration == identity else (argument,))
            }
            arguments = tuple(sorted(alternatives, key=TypeReference.model_dump_json))
        return TypeReference(declaration=identity, arguments=arguments)


class UniversalVocabulary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: VocabularyRevision = Field(description="Revision fixing the vocabulary meanings and generic arities.")
    primitives: dict[PrimitiveKind, ModelIdentity] = Field(
        description="Universal primitive identities by vocabulary key."
    )
    constructors: dict[ConstructorKind, ModelIdentity] = Field(
        description="Universal constructor identities by vocabulary key."
    )
