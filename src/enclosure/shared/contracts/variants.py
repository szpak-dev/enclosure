from dataclasses import dataclass
from enum import StrEnum

from pydantic import Field, GetPydanticSchema
from pydantic.fields import FieldInfo
from pydantic_core import core_schema


@dataclass(frozen=True)
class VariantTag:
    value: StrEnum

    def defaulted(self, description: str) -> FieldInfo:
        return self.constrain(Field(default=self.value, description=description), ())

    def required(self, description: str, *alternatives: StrEnum) -> FieldInfo:
        return self.constrain(Field(description=description), alternatives)

    def constrain(self, field: FieldInfo, alternatives: tuple[StrEnum, ...]) -> FieldInfo:
        allowed = [self.value, *alternatives]
        field.metadata.append(GetPydanticSchema(lambda _source, _handler: core_schema.literal_schema(allowed)))
        return field
