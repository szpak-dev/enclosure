from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "java"


class ProfileVersion(StrEnum):
    CURRENT = "5"


class RuleVersion(StrEnum):
    CURRENT = "4"


class SourceName(StrEnum):
    STRING_CLASS = "String"
    INT = "int"
    INTEGER_CLASS = "Integer"
    FLOAT = "float"
    DOUBLE = "double"
    BOOLEAN = "boolean"
    BOOLEAN_CLASS = "Boolean"
    LIST_CLASS = "List"
    SET_CLASS = "Set"
    MAP_CLASS = "Map"
    VOID = "void"
