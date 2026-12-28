from dataclasses import dataclass
from enum import StrEnum

from .errors import UniversalContractError
from .universal import (
    ArityLimit,
    FiniteArity,
    ModelIdentity,
    TypeArity,
    TypeDeclarationKind,
    TypeReference,
    UnboundedArity,
    UniversalContractModel,
    UniversalNamespace,
    VocabularyRevision,
)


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
    CALLABLE = "Callable"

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


@dataclass(frozen=True)
class UniversalVocabulary:
    revision: VocabularyRevision

    def arity(self, constructor: ConstructorKind) -> TypeArity:
        if constructor == ConstructorKind.CALLABLE and self.revision != VocabularyRevision.V2:
            raise UniversalContractError("Callable requires vocabulary V2.")
        if constructor in (ConstructorKind.PRODUCT, ConstructorKind.CHOICE, ConstructorKind.CALLABLE):
            minimum = {ConstructorKind.PRODUCT: 0, ConstructorKind.CHOICE: 2, ConstructorKind.CALLABLE: 1}
            return TypeArity(minimum=minimum[constructor], maximum=ArityLimit(UnboundedArity()))
        count = 2 if constructor == ConstructorKind.MAP else 1
        return TypeArity(minimum=count, maximum=ArityLimit(FiniteArity(value=count)))

    def validate(self, model: UniversalContractModel) -> None:
        if model.vocabulary_revision != self.revision:
            raise UniversalContractError("Model and correspondence vocabulary revisions differ.")
        core = {item.identity.key: item for item in model.types if item.identity.namespace == UniversalNamespace.CORE}
        constructors = set(ConstructorKind)
        if self.revision == VocabularyRevision.V1:
            constructors.remove(ConstructorKind.CALLABLE)
            if ConstructorKind.CHOICE not in core and not any(item.alternatives for item in model.types):
                constructors.remove(ConstructorKind.CHOICE)
        if set(core) != {item.value for item in (*PrimitiveKind, *constructors)}:
            raise UniversalContractError("The core vocabulary does not match the pinned revision.")
        for primitive in PrimitiveKind:
            item = core[primitive]
            if item.name != primitive or item.kind != TypeDeclarationKind.PRIMITIVE:
                raise UniversalContractError(f"Invalid primitive declaration {primitive}.")
        for constructor in constructors:
            item = core[constructor]
            if (
                item.name != constructor
                or item.kind != TypeDeclarationKind.CONSTRUCTOR
                or item.parameters
                or item.arity != self.arity(constructor)
            ):
                raise UniversalContractError(f"Invalid constructor declaration {constructor}.")
