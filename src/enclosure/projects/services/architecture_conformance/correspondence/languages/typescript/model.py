from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "typescript"


class ProfileVersion(StrEnum):
    CURRENT = "6"


class RuleVersion(StrEnum):
    CURRENT = "5"


class SourceName(StrEnum):
    STRING = "string"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY_CLASS = "Array"
    SET_CLASS = "Set"
    MAP_CLASS = "Map"
