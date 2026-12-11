from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "typescript"


class ProfileVersion(StrEnum):
    CURRENT = "4"


class RuleVersion(StrEnum):
    CURRENT = "3"


class SourceName(StrEnum):
    STRING = "string"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY_CLASS = "Array"
    SET_CLASS = "Set"
    MAP_CLASS = "Map"
    VOID = "void"
