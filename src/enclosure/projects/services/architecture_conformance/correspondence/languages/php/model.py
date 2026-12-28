from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "php"


class ProfileVersion(StrEnum):
    CURRENT = "7"


class RuleVersion(StrEnum):
    CURRENT = "6"


class SourceName(StrEnum):
    STRING = "string"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
