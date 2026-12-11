from enum import StrEnum


class ProfileIdentity(StrEnum):
    LANGUAGE = "ruby"


class ProfileVersion(StrEnum):
    CURRENT = "5"


class RuleVersion(StrEnum):
    CURRENT = "4"


class SourceName(StrEnum):
    STRING_CLASS = "String"
    INTEGER_CLASS = "Integer"
    FLOAT_CLASS = "Float"
    TRUE_CLASS = "TrueClass"
    FALSE_CLASS = "FalseClass"
    ARRAY_CLASS = "Array"
    HASH_CLASS = "Hash"
