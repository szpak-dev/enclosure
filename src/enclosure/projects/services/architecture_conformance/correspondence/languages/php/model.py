from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "php"


class ProfileVersion(StrEnum):
    CURRENT = "4"


class RuleVersion(StrEnum):
    CURRENT = "3"


class SourceName(StrEnum):
    STRING = "string"
    INT = "int"
    INTEGER = "integer"
    FLOAT = "float"
    BOOL = "bool"
    VOID = "void"
