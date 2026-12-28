from enum import StrEnum
from functools import cached_property
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

from .errors import UniversalContractError
from .variants import VariantTag


class ModelIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    namespace: str = Field(min_length=1, description="Case-sensitive namespace owning the universal declaration.")
    key: str = Field(min_length=1, description="Stable declaration key within its namespace.")


class StructuralDiagramKind(StrEnum):
    CLASS_DIAGRAM = "classDiagram"
    TREE_VIEW = "treeView-beta"


class StructuralElementKind(StrEnum):
    CLASS = "class"


class VocabularyRevision(StrEnum):
    V1 = "v1"
    V2 = "v2"


class UniversalNamespace(StrEnum):
    CORE = "uml.core"


class ArityLimitKind(StrEnum):
    FINITE = "finite"
    UNBOUNDED = "unbounded"


class FiniteArity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ArityLimitKind = VariantTag(ArityLimitKind.FINITE).defaulted("A finite generic argument limit.")
    value: int = Field(ge=0, description="Maximum number of ordered type arguments.")


class UnboundedArity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ArityLimitKind = VariantTag(ArityLimitKind.UNBOUNDED).defaulted("No upper generic argument limit.")


class ArityLimit(RootModel):
    model_config = ConfigDict(frozen=True)
    root: FiniteArity | UnboundedArity = Field(discriminator="kind")


class TypeArity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    minimum: int = Field(ge=0, description="Minimum number of ordered type arguments.")
    maximum: ArityLimit = Field(description="Finite or explicitly unbounded upper argument limit.")

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        maximum = self.maximum.root
        if maximum.kind == ArityLimitKind.FINITE and maximum.value < self.minimum:
            raise UniversalContractError("Maximum type arity is below its minimum.")
        return self

    def accepts(self, count: int) -> bool:
        maximum = self.maximum.root
        return count >= self.minimum and (maximum.kind == ArityLimitKind.UNBOUNDED or count <= maximum.value)


class UniversalResultKeyword(StrEnum):
    VOID = "Void"


class TypeDeclarationKind(StrEnum):
    PRIMITIVE = "primitive"
    NOMINAL = "nominal"
    PARAMETER = "parameter"
    CONSTRUCTOR = "constructor"


class TypeDeclaration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    identity: ModelIdentity = Field(description="Stable semantic identity of this type declaration.")
    name: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", description="Language-neutral diagram type name.")
    kind: TypeDeclarationKind = Field(description="Universal declaration category.")
    parameters: tuple[ModelIdentity, ...] = Field(description="Ordered identities of nominal generic parameters.")
    arity: TypeArity = Field(description="Permitted number of ordered generic arguments.")
    alternatives: tuple[ModelIdentity, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
        description="Distinct registered named alternatives for a closed nominal choice, in canonical order.",
    )

    def canonical(self) -> Self:
        ordered = tuple(sorted(self.alternatives, key=lambda item: (item.namespace, item.key)))
        return self.model_copy(update={"alternatives": ordered}) if ordered != self.alternatives else self


class TypeReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    declaration: ModelIdentity = Field(description="Registered universal declaration referenced by this type.")
    arguments: tuple["TypeReference", ...] = Field(description="Ordered recursive universal type arguments.")


class UniversalContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    vocabulary_revision: VocabularyRevision = Field(
        default=VocabularyRevision.V1,
        exclude_if=lambda revision: revision == VocabularyRevision.V1,
        description="Original model documents without a vocabulary field belong to V1.",
    )
    revision: str = Field(min_length=1, description="Content digest of this immutable universal model.")
    types: tuple[TypeDeclaration, ...] = Field(description="Complete registry of universal type declarations.")

    @model_validator(mode="after")
    def validate_registry(self) -> Self:
        identities = self.by_identity
        if len(identities) != len(self.types) or len({item.name for item in self.types}) != len(self.types):
            raise UniversalContractError("Universal type identities and names must be unique.")
        for item in self.types:
            if item.alternatives:
                if item.kind != TypeDeclarationKind.NOMINAL or item.parameters:
                    raise UniversalContractError("A closed choice must be a non-generic nominal declaration.")
                self.validate_choice(item.alternatives)
            if item.name == UniversalResultKeyword.VOID:
                raise UniversalContractError("Void is reserved for a no-result signature.")
            if len(set(item.parameters)) != len(item.parameters):
                raise UniversalContractError("Generic parameter identities must be distinct.")
            for parameter in item.parameters:
                if parameter not in identities or identities[parameter].kind != TypeDeclarationKind.PARAMETER:
                    raise UniversalContractError("Generic parameters must reference registered parameter declarations.")
            if item.kind in (TypeDeclarationKind.PRIMITIVE, TypeDeclarationKind.PARAMETER):
                if item.parameters or item.arity != TypeArity(minimum=0, maximum=ArityLimit(FiniteArity(value=0))):
                    raise UniversalContractError("Primitive and parameter declarations have zero arity.")
            if item.kind == TypeDeclarationKind.NOMINAL:
                count = len(item.parameters)
                if item.arity != TypeArity(minimum=count, maximum=ArityLimit(FiniteArity(value=count))):
                    raise UniversalContractError("Nominal arity must match its ordered parameter declarations.")
        return self

    def validate_choice(self, alternatives: tuple[ModelIdentity, ...]) -> None:
        if len(alternatives) < 2 or len(set(alternatives)) != len(alternatives):
            raise UniversalContractError("A closed choice requires at least two distinct alternatives.")
        for identity in alternatives:
            declaration = self.resolve(identity)
            if (
                declaration.kind not in (TypeDeclarationKind.NOMINAL, TypeDeclarationKind.PRIMITIVE)
                or declaration.parameters
                or declaration.alternatives
            ):
                raise UniversalContractError("Choice alternatives must be concrete, zero-arity named types.")

    @cached_property
    def by_identity(self) -> dict[ModelIdentity, TypeDeclaration]:
        return {item.identity: item for item in self.types}

    def resolve(self, identity: ModelIdentity) -> TypeDeclaration:
        try:
            return self.by_identity[identity]
        except KeyError as error:
            raise UniversalContractError(f"Unknown universal identity {identity.namespace}:{identity.key}.") from error

    def named(self, name: str) -> TypeDeclaration:
        for declaration in self.types:
            if declaration.name == name:
                return declaration
        raise UniversalContractError(f"Unregistered universal type name {name!r}.")

    def validate_reference(self, reference: TypeReference) -> None:
        declaration = self.resolve(reference.declaration)
        if not declaration.arity.accepts(len(reference.arguments)):
            raise UniversalContractError(f"Invalid generic arity for {declaration.name}.")
        for argument in reference.arguments:
            self.validate_reference(argument)
