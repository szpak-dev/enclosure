import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from shutil import copyfile

from pydantic import JsonValue


class Language(StrEnum):
    PYTHON = "python"
    TYPESCRIPT = "typescript"
    PHP = "php"
    JAVA = "java"
    RUBY = "ruby"


class Conclusion(StrEnum):
    CONFORMS = "conforms"
    DOES_NOT_CONFORM = "does_not_conform"
    UNVERIFIED = "unverified"


class Finding(StrEnum):
    MISSING = "missing"
    MISMATCHED = "mismatched"
    UNEXPECTED = "unexpected"
    UNVERIFIED = "unverified"


class Facet(StrEnum):
    FILE = "file"
    DECLARATION = "declaration_name"
    PROPERTY = "property_name"
    PROPERTY_TYPE = "property_type"
    OPERATION = "operation_name"
    PARAMETERS = "parameters"
    PARAMETER_TYPE = "parameter_type"
    RESULT = "result"
    RESULT_TYPE = "result_type"


class Source(StrEnum):
    CLOSED_ALIAS = "closed_alias"
    BARE_CALLABLE = "bare_callable"
    CHANGED_OUTPUT = "changed_output"
    INTERSECTION = "intersection"
    NAMED_LIST = "named_list"
    NESTED_CHOICE = "nested_choice"
    NULLABLE = "nullable"
    OPTIONAL_INPUT = "optional_input"
    ORDERED = "ordered"
    QUALIFIED_LIST = "qualified_list"
    RAW_LIST = "raw_list"
    REST_INPUT = "rest_input"
    REVERSED_INPUTS = "reversed_inputs"
    UNKNOWN_INPUTS = "unknown_inputs"
    UNKNOWN_RESULT = "unknown_result"
    UNSPECIFIED = "unspecified"
    UNTYPED_BLOCK = "untyped_block"
    WILDCARD = "wildcard"
    ZERO_INPUTS = "zero_inputs"
    ANNOTATED = "annotated"
    ANNOTATED_QUALIFIED = "annotated_qualified"
    ANNOTATED_EXTENSIONS = "annotated_extensions"
    ANNOTATED_UNKNOWN = "annotated_unknown"
    ANNOTATED_UNION = "annotated_union"
    ANNOTATED_LITERAL = "annotated_literal"
    ANNOTATED_MISSING_METADATA = "annotated_missing_metadata"
    ANNOTATED_MISSING_TYPE = "annotated_missing_type"
    ANNOTATED_REPEATED = "annotated_repeated"
    ANNOTATED_NESTED = "annotated_nested"
    ANNOTATED_INTEGER = "annotated_integer"
    ANNOTATED_METADATA_CHANGE = "annotated_metadata_change"
    ENUM_RESTRICTION = "enum_restriction"
    ENUM_EXTERNAL = "enum_external"
    ENUM_MIXED = "enum_mixed"
    ENUM_PARTIAL = "enum_partial"
    ENUM_LOCAL = "enum_local"
    CHOICE_EXTRA = "choice_extra"
    CHOICE_UNKNOWN = "choice_unknown"
    CHOICE_EXACT = "choice_exact"
    GENERIC_CHOICE_WRONG = "generic_choice_wrong"
    GENERIC_CHOICE_EXACT = "generic_choice_exact"
    BASELINE = "baseline"
    METHODS = "methods"
    METHOD_PARAMETER = "method_parameter"
    METHOD_RESULT = "method_result"
    RENAMED_CLASS = "renamed_class"
    RENAMED_METHOD = "renamed_method"
    PROPERTY_INTEGER = "property_integer"
    PARAMETER_INTEGER = "parameter_integer"
    RESULT_INTEGER = "result_integer"
    MISSING_CLASS = "missing_class"
    MISSING_PROPERTY = "missing_property"
    MISSING_METHOD = "missing_method"
    RENAMED_PARAMETER = "renamed_parameter"
    EXTRA_PARAMETER = "extra_parameter"
    NO_PARAMETERS = "no_parameters"
    ABSENT_ANNOTATION = "absent_annotation"
    UNION = "union"
    CALLABLE = "callable"
    LITERAL = "literal"
    NESTED = "nested"
    NESTED_OWNER = "nested_owner"
    SEQUENCE = "sequence"
    VOID = "void"
    VOID_ARGUMENTS = "void_arguments"
    TOKEN = "token"
    TWO_PARAMETERS = "two_parameters"
    REORDERED_PARAMETERS = "reordered_parameters"
    SAME_FILE = "same_file"
    AMBIGUOUS_CLASS = "ambiguous_class"
    AMBIGUOUS_METHOD = "ambiguous_method"
    EMPTY = "empty"
    MALFORMED = "malformed"
    SEMANTICS = "semantics"
    PARTIAL_PROPERTIES = "partial_properties"
    PARTIAL_PROPERTIES_KNOWN = "partial_properties_known"
    MISSING_RESULT_ANNOTATION = "missing_result_annotation"
    NESTED_UNKNOWN = "nested_unknown"
    NESTED_MISMATCH = "nested_mismatch"
    NESTED_UNION = "nested_union"
    WRONG_ARITY = "wrong_arity"
    POSITION = "position"
    POSITION_MISMATCH = "position_mismatch"
    POSITION_FIRST_MISMATCH = "position_first_mismatch"
    MIXED_OUTCOMES = "mixed_outcomes"
    DESTRUCTURED = "destructured"
    SET = "set"
    FROZENSET = "frozenset"
    FROZENSET_UNKNOWN = "frozenset_unknown"
    MAP = "map"
    MAPPING = "mapping"
    MAPPING_UNKNOWN = "mapping_unknown"
    MAPPING_REVERSED = "mapping_reversed"
    MAP_REVERSED = "map_reversed"
    PRODUCT = "product"
    PRODUCT_REVERSED = "product_reversed"
    REAL = "real"
    BOOLEAN = "boolean"
    BYTES = "bytes"
    BOXED = "boxed"
    SEQUENCE_SET = "sequence_set"
    OWNER_DECOY = "owner_decoy"
    AMBIGUOUS_PROPERTY = "ambiguous_property"
    OVERLOADED = "overloaded"
    MANY_PROPERTIES = "many_properties"
    MANY_MISMATCHES = "many_mismatches"
    REPEATED_TUPLE = "repeated_tuple"
    FIXED_TUPLE = "fixed_tuple"
    EMPTY_TUPLE = "empty_tuple"
    NESTED_REPEATED = "nested_repeated"
    REPEATED_UNKNOWN = "repeated_unknown"
    REPEATED_UNION = "repeated_union"
    COMPUTED = "computed"
    CACHED = "cached"
    ORDINARY_METHOD = "ordinary_method"
    ENUM_STRING = "enum_string"
    ENUM_INTEGER = "enum_integer"
    NOMINAL_INTEGER = "nominal_integer"


class Document(StrEnum):
    CALLABLE_CLASS = "callable-class"
    ZERO_INPUT_CLASS = "zero-input-class"
    CALLABLE_TYPES = "callable-types"
    INVENTORY = "inventory"
    TYPE_EXPECTATIONS = "type-expectations"
    SOURCE_TYPES = "source-types"
    MODEL = "model"
    CHOICE_TYPES = "choice-types"
    CHOICE_CLASS = "choice-class"
    GENERIC_CHOICE_CLASS = "generic-choice-class"
    REDUCED_MODEL = "reduced-model"
    METHODS_CLASS = "methods-class"
    LARGE_MODEL = "large-model"
    CLASS = "class"
    NESTED_CLASS = "nested-class"
    SEQUENCE_CLASS = "sequence-class"
    VOID_CLASS = "void-class"
    TOKEN_CLASS = "token-class"
    OTHER_TOKEN_CLASS = "other-token-class"
    TWO_PARAMETERS_CLASS = "two-parameters-class"
    PROPERTY_CLASS = "property-class"
    OPERATION_CLASS = "operation-class"
    INTEGER_CLASS = "integer-class"
    TWO_CLASSES = "two-classes"
    POSITION_CLASS = "position-class"
    SET_CLASS = "set-class"
    MAP_CLASS = "map-class"
    MAP_REAL_CLASS = "map-real-class"
    PRODUCT_CLASS = "product-class"
    REAL_CLASS = "real-class"
    BOOLEAN_CLASS = "boolean-class"
    BYTES_CLASS = "bytes-class"
    MANY_PROPERTIES_CLASS = "many-properties-class"
    SINGLE_PRODUCT_CLASS = "single-product-class"
    EMPTY_PRODUCT_CLASS = "empty-product-class"
    ENUM_CLASS = "enum-class"
    TEMPLATE_TREE = "template-tree"
    SOURCE_TREE = "source-tree"


@dataclass(frozen=True)
class Documents:
    vocabulary: str = "v1"
    directory: Path = Path(__file__).parents[2] / "fixtures" / "conformance"

    def read(self, document: Document) -> dict[str, JsonValue]:
        content = json.loads((self.directory / f"{document}.json").read_text(encoding="utf-8"))
        if document == Document.MODEL and self.vocabulary == "v2":
            content["vocabulary_revision"] = self.vocabulary
            content["types"].extend(self.read(Document.CHOICE_TYPES)["types"])
            content["types"].extend(self.read(Document.CALLABLE_TYPES)["types"])
        return content

    def attack(self, category: str, name: str) -> dict[str, JsonValue]:
        return json.loads((self.directory / "attacks" / category / f"{name}.json").read_text(encoding="utf-8"))

    def profile(self, language: Language) -> dict[str, JsonValue]:
        profiles = json.loads((self.directory / "profiles.json").read_text(encoding="utf-8"))
        return next(item for item in profiles if item["profile_id"] == language)

    def retired_profile(self, language: Language) -> dict[str, JsonValue]:
        profiles = json.loads((self.directory / "retired-profiles.json").read_text(encoding="utf-8"))
        return next(item for item in profiles if item["profile_id"] == language)

    def source(self, language: Language, variant: Source) -> Path:
        return next((self.directory.parent / "source" / "conformance" / language / variant).iterdir())

    def install(self, root: Path, language: Language, variant: Source) -> Path:
        source = self.source(language, variant)
        destination = root / "src" / "example" / source.name.removesuffix(".fixture")
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source, destination)
        return destination
