from enum import StrEnum
from functools import cached_property
from typing import Annotated, Literal

from modwire.application import SourceTupleElementMode, SourceTypeKind
from pydantic import BaseModel, ConfigDict, Field, RootModel, field_serializer

from .path import RelativeSourcePath
from .universal import ModelIdentity, UniversalContractModel


class MappingFidelity(StrEnum):
    FACTS_PRESERVED = "facts_preserved"
    PARTIAL = "partial"
    UNSUPPORTED = "unsupported"


class RoundTripGuarantee(StrEnum):
    NOT_GUARANTEED = "not_guaranteed"
    ASSERTED_FACTS_PRESERVED = "asserted_facts_preserved"


class UnverifiedReason(StrEnum):
    EXTRACTION_UNSUPPORTED = "extraction_unsupported"
    TYPE_NOT_OBSERVED = "type_not_observed"
    INCOMPLETE_INVENTORY = "incomplete_inventory"
    PARENT_NOT_BOUND = "parent_not_bound"
    PATH_UNAVAILABLE = "path_unavailable"
    UNSUPPORTED_PROFILE = "unsupported_profile"
    UNKNOWN_LANGUAGE_VERSION = "unknown_language_version"
    NO_APPLICABLE_RULE = "no_applicable_rule"
    RULE_PRECONDITION_UNPROVEN = "rule_precondition_unproven"
    AMBIGUOUS_RULES = "ambiguous_rules"
    UNRESOLVED_NOMINAL_IDENTITY = "unresolved_nominal_identity"
    AMBIGUOUS_DECLARATION = "ambiguous_declaration"
    AMBIGUOUS_OPERATION = "ambiguous_operation"
    UNSUPPORTED_SOURCE_FORM = "unsupported_source_form"
    ASSERTED_FACT_LOSS = "asserted_fact_loss"


class SourceVersionKind(StrEnum):
    KNOWNSOURCEVERSION = "KnownSourceVersion"
    UNKNOWNSOURCEVERSION = "UnknownSourceVersion"


class VersionConstraintKind(StrEnum):
    VERSIONINDEPENDENT = "VersionIndependent"
    SUPPORTEDVERSIONS = "SupportedVersions"


class SourceNameSelectorKind(StrEnum):
    EXACTSOURCENAMES = "ExactSourceNames"
    ANYSOURCENAME = "AnySourceName"


class SourceRepresentationKind(StrEnum):
    NAMEDSOURCEREPRESENTATION = "NamedSourceRepresentation"
    ARRAYSOURCEREPRESENTATION = "ArraySourceRepresentation"
    PRODUCTSOURCEREPRESENTATION = "ProductSourceRepresentation"
    NORESULTSOURCEREPRESENTATION = "NoResultSourceRepresentation"
    TYPEARGUMENTSOURCEREPRESENTATION = "TypeArgumentSourceRepresentation"
    UNSUPPORTEDSOURCEREPRESENTATION = "UnsupportedSourceRepresentation"


class AnySourceName(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceNameSelectorKind.ANYSOURCENAME] = Field(
        default=SourceNameSelectorKind.ANYSOURCENAME, description="Selects the AnySourceName variant."
    )


class ExactSourceNames(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceNameSelectorKind.EXACTSOURCENAMES] = Field(
        default=SourceNameSelectorKind.EXACTSOURCENAMES, description="Selects the ExactSourceNames variant."
    )
    names: frozenset[str] = Field(min_length=1, description="Names carried by ExactSourceNames.")

    @field_serializer("names")
    def serialize_names(self, names: frozenset[str]) -> tuple[str, ...]:
        return tuple(sorted(names))


class KnownSourceVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceVersionKind.KNOWNSOURCEVERSION] = Field(
        default=SourceVersionKind.KNOWNSOURCEVERSION, description="Selects the KnownSourceVersion variant."
    )
    value: str = Field(description="Value carried by KnownSourceVersion.")


class NoResultSourceRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceRepresentationKind.NORESULTSOURCEREPRESENTATION] = Field(
        default=SourceRepresentationKind.NORESULTSOURCEREPRESENTATION,
        description="Selects the NoResultSourceRepresentation variant.",
    )


class ProfileRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    profile_id: str = Field(description="Profile id carried by ProfileRevision.")
    version: str = Field(description="Version carried by ProfileRevision.")
    digest: str = Field(description="Digest carried by ProfileRevision.")


class SourceNameReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope_key: str = Field(description="Scope key carried by SourceNameReference.")
    path: RelativeSourcePath = Field(description="Path carried by SourceNameReference.")
    owners: tuple[str, ...] = Field(description="Owners carried by SourceNameReference.")
    name: str = Field(description="Name carried by SourceNameReference.")


class NominalCorrespondence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(description="Id carried by NominalCorrespondence.")
    universal_identity: ModelIdentity = Field(description="Universal identity carried by NominalCorrespondence.")
    source: SourceNameReference = Field(description="Source carried by NominalCorrespondence.")
    profile: ProfileRevision = Field(description="Profile carried by NominalCorrespondence.")


class SupportedVersions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[VersionConstraintKind.SUPPORTEDVERSIONS] = Field(
        default=VersionConstraintKind.SUPPORTEDVERSIONS, description="Selects the SupportedVersions variant."
    )
    values: frozenset[str] = Field(min_length=1, description="Values carried by SupportedVersions.")


class TypeArgumentSourceRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceRepresentationKind.TYPEARGUMENTSOURCEREPRESENTATION] = Field(
        default=SourceRepresentationKind.TYPEARGUMENTSOURCEREPRESENTATION,
        description="Selects the TypeArgumentSourceRepresentation variant.",
    )
    position: int = Field(ge=0, description="Position carried by TypeArgumentSourceRepresentation.")


class UnknownSourceVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceVersionKind.UNKNOWNSOURCEVERSION] = Field(
        default=SourceVersionKind.UNKNOWNSOURCEVERSION, description="Selects the UnknownSourceVersion variant."
    )


class UnsupportedSourceRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION] = Field(
        default=SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION,
        description="Selects the UnsupportedSourceRepresentation variant.",
    )
    reason: UnverifiedReason = Field(description="Reason carried by UnsupportedSourceRepresentation.")


class VersionIndependent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[VersionConstraintKind.VERSIONINDEPENDENT] = Field(
        default=VersionConstraintKind.VERSIONINDEPENDENT, description="Selects the VersionIndependent variant."
    )


class SourceVersion(RootModel[Annotated[KnownSourceVersion | UnknownSourceVersion, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class SourceScanPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    excluded_patterns: tuple[str, ...] = Field(description="Glob patterns excluded from source traversal.")
    follow_symlinks: bool = Field(description="Whether source traversal follows symbolic links.")


class LanguageScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    key: str = Field(min_length=1, description="Key carried by LanguageScope.")
    root: RelativeSourcePath = Field(description="Root carried by LanguageScope.")
    profile: ProfileRevision = Field(description="Profile carried by LanguageScope.")
    language: str = Field(min_length=1, description="Language carried by LanguageScope.")
    language_version: SourceVersion = Field(description="Language version carried by LanguageScope.")
    dialect: SourceVersion = Field(description="Dialect carried by LanguageScope.")
    scan_policy: SourceScanPolicy = Field(
        description="Explicit traversal policy for this language scope, independent of report and coverage exclusions."
    )


class CorrespondenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    configuration_digest: str = Field(description="Configuration digest carried by CorrespondenceContext.")
    scope: LanguageScope = Field(description="Scope carried by CorrespondenceContext.")
    model: UniversalContractModel = Field(description="Model carried by CorrespondenceContext.")
    profile: ProfileRevision = Field(description="Profile carried by CorrespondenceContext.")
    nominal_bindings: tuple[NominalCorrespondence, ...] = Field(
        description="Nominal bindings carried by CorrespondenceContext."
    )

    @cached_property
    def nominal_bindings_by_source(self) -> dict[SourceNameReference, NominalCorrespondence]:
        return {binding.source: binding for binding in self.nominal_bindings if binding.profile == self.profile}


class VersionConstraint(RootModel[Annotated[VersionIndependent | SupportedVersions, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class ProfileApplicability(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    versions: VersionConstraint = Field(description="Versions carried by ProfileApplicability.")
    dialects: VersionConstraint = Field(description="Dialects carried by ProfileApplicability.")


class SourceNameSelector(RootModel[Annotated[ExactSourceNames | AnySourceName, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class NamedSourceTypeSelector(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceTypeKind.NAMED] = Field(
        default=SourceTypeKind.NAMED, description="Selects a named source type and its generic arguments."
    )
    names: SourceNameSelector = Field(description="Source names selected by this rule.")


class ArraySourceTypeSelector(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceTypeKind.ARRAY] = Field(
        default=SourceTypeKind.ARRAY, description="Selects the producer's array type form."
    )


class TupleSourceTypeSelector(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceTypeKind.TUPLE] = Field(
        default=SourceTypeKind.TUPLE, description="Selects the producer's tuple type form."
    )
    element_mode: SourceTupleElementMode = Field(description="Exact fixed or repeated tuple element mode.")


class SourceTypeSelector(
    RootModel[
        Annotated[
            NamedSourceTypeSelector | ArraySourceTypeSelector | TupleSourceTypeSelector, Field(discriminator="kind")
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class CorrespondenceLanguage(StrEnum):
    PYTHON = "python"
    TYPESCRIPT = "typescript"
    PHP = "php"
    JAVA = "java"
    RUBY = "ruby"


class CorrespondenceVersion(StrEnum):
    V2 = "2"
    V3 = "3"


class SourceBuiltinName(StrEnum):
    ANNOTATED = "Annotated"
    TYPING_ANNOTATED = "typing.Annotated"
    EXTENSIONS_ANNOTATED = "typing_extensions.Annotated"
    STR = "str"
    STRING = "string"
    STRING_CLASS = "String"
    INT = "int"
    INTEGER = "integer"
    INTEGER_CLASS = "Integer"
    FLOAT = "float"
    FLOAT_CLASS = "Float"
    NUMBER = "number"
    DOUBLE = "double"
    BOOL = "bool"
    BOOLEAN = "boolean"
    BOOLEAN_CLASS = "Boolean"
    TRUE_CLASS = "TrueClass"
    FALSE_CLASS = "FalseClass"
    BYTES = "bytes"
    LIST = "list"
    LIST_CLASS = "List"
    SEQUENCE_CLASS = "Sequence"
    SET = "set"
    FROZENSET = "frozenset"
    SET_CLASS = "Set"
    DICT = "dict"
    MAPPING_CLASS = "Mapping"
    MAP_CLASS = "Map"
    ARRAY_CLASS = "Array"
    ARRAY = "array"
    HASH_CLASS = "Hash"
    NONE = "None"
    NONE_TYPE = "NoneType"
    VOID = "void"
    VOID_CLASS = "Void"
    NIL_CLASS = "NilClass"
    NIL = "nil"
    NULL = "null"


class ArraySourceRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceRepresentationKind.ARRAYSOURCEREPRESENTATION] = Field(
        default=SourceRepresentationKind.ARRAYSOURCEREPRESENTATION,
        description="Selects the ArraySourceRepresentation variant.",
    )
    element: "SourceRepresentation" = Field(description="Element carried by ArraySourceRepresentation.")
    rank: int = Field(gt=0, description="Rank carried by ArraySourceRepresentation.")


class NamedSourceRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceRepresentationKind.NAMEDSOURCEREPRESENTATION] = Field(
        default=SourceRepresentationKind.NAMEDSOURCEREPRESENTATION,
        description="Selects the NamedSourceRepresentation variant.",
    )
    name: str = Field(description="Name carried by NamedSourceRepresentation.")
    arguments: tuple["SourceRepresentation", ...] = Field(description="Arguments carried by NamedSourceRepresentation.")


class ProductSourceRepresentation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[SourceRepresentationKind.PRODUCTSOURCEREPRESENTATION] = Field(
        default=SourceRepresentationKind.PRODUCTSOURCEREPRESENTATION,
        description="Selects the ProductSourceRepresentation variant.",
    )
    elements: tuple["SourceRepresentation", ...] = Field(description="Elements carried by ProductSourceRepresentation.")


class SourceRepresentation(
    RootModel[
        Annotated[
            NamedSourceRepresentation
            | ArraySourceRepresentation
            | ProductSourceRepresentation
            | NoResultSourceRepresentation
            | TypeArgumentSourceRepresentation
            | UnsupportedSourceRepresentation,
            Field(discriminator="kind"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class CorrespondenceRuleFamily(StrEnum):
    TYPE = "type"
    TYPE_ANNOTATIONS = "type_annotations"
    DECLARATIONS = "declarations"
    SIGNATURES = "signatures"
    NOMINAL = "nominal"


class TypeRuleReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    family: Literal[CorrespondenceRuleFamily.TYPE] = Field(
        default=CorrespondenceRuleFamily.TYPE,
        description="Rule maps an explicit source type form to a universal identity.",
    )
    language: CorrespondenceLanguage = Field(description="Source language governed by the rule.")
    selector: SourceTypeSelector = Field(description="Exact source form and names selected by this rule.")
    target: ModelIdentity = Field(description="Universal identity produced by this rule.")


class StructuralRuleReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    family: Literal[
        CorrespondenceRuleFamily.DECLARATIONS,
        CorrespondenceRuleFamily.SIGNATURES,
        CorrespondenceRuleFamily.TYPE_ANNOTATIONS,
    ] = Field(
        description="Structural facts supplied by the rule.",
    )
    language: CorrespondenceLanguage = Field(description="Source language governed by the rule.")


class NominalRuleReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    family: Literal[CorrespondenceRuleFamily.NOMINAL] = Field(
        default=CorrespondenceRuleFamily.NOMINAL,
        description="Rule derives from an explicitly published nominal binding.",
    )
    binding_id: str = Field(description="Exact nominal binding identifier within the pinned configuration.")


class RuleReference(
    RootModel[
        Annotated[
            TypeRuleReference | StructuralRuleReference | NominalRuleReference,
            Field(discriminator="family"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class RuleRevision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    reference: RuleReference = Field(description="Structured identity of the rule.")
    version: str = Field(description="Version of the rule implementation.")
    digest: str = Field(description="Digest of the exact rule configuration and directional capabilities.")
