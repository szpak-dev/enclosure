from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "python"


class ProfileVersion(StrEnum):
    CURRENT = "7"


class RuleVersion(StrEnum):
    CURRENT = "5"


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
