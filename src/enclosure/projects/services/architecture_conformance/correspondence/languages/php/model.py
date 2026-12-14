from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "php"


class ProfileVersion(StrEnum):
    CURRENT = "6"


class RuleVersion(StrEnum):
    CURRENT = "5"


class SourceName(StrEnum):
    STRING = "string"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    VOID = "void"
