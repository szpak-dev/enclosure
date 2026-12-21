from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "python"


class ProfileVersion(StrEnum):
    CURRENT = "6"


class RuleVersion(StrEnum):
    CURRENT = "4"


class SourceName(StrEnum):
    STR = "str"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    BYTES = "bytes"
    LIST = "list"
    SEQUENCE_CLASS = "Sequence"
    SET = "set"
    FROZENSET = "frozenset"
    DICT = "dict"
    MAPPING_CLASS = "Mapping"
    NONE = "None"
    NONE_TYPE = "NoneType"
    LITERAL = "Literal"
    TYPING_LITERAL = "typing.Literal"
    EXTENSIONS_LITERAL = "typing_extensions.Literal"
    ANNOTATED = "Annotated"
    TYPING_ANNOTATED = "typing.Annotated"
    EXTENSIONS_ANNOTATED = "typing_extensions.Annotated"


class LanguageRuleKey(StrEnum):
    ANNOTATED = "annotated"
    ENUM_MEMBER = "enum_member"
