from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel


class DiagramMemberKind(StrEnum):
    PROPERTY = "property"
    OPERATION = "operation"
    PARAMETER = "parameter"


class DiagramPropertyReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[DiagramMemberKind.PROPERTY] = Field(
        default=DiagramMemberKind.PROPERTY, description="An exact property name."
    )
    name: str = Field(min_length=1, description="Property name within its class depiction.")


class DiagramOperationReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[DiagramMemberKind.OPERATION] = Field(
        default=DiagramMemberKind.OPERATION, description="A revision-scoped operation."
    )
    position: int = Field(ge=0, description="Zero-based operation position within the class depiction.")
    name: str = Field(min_length=1, description="Exact operation name at the selected position.")


class DiagramParameterReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[DiagramMemberKind.PARAMETER] = Field(
        default=DiagramMemberKind.PARAMETER, description="A revision-scoped operation parameter."
    )
    operation_position: int = Field(ge=0, description="Zero-based owning operation position.")
    position: int = Field(ge=0, description="Zero-based parameter position within the operation.")
    name: str = Field(min_length=1, description="Exact parameter name at the selected position.")


class DiagramMemberReference(
    RootModel[
        Annotated[
            DiagramPropertyReference | DiagramOperationReference | DiagramParameterReference,
            Field(discriminator="kind"),
        ]
    ]
):
    model_config = ConfigDict(frozen=True)


class DiagramFacet(StrEnum):
    TYPE = "type"
    RESULT = "result"


class DiagramFacetCoordinate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    diagram_id: str = Field(min_length=1, description="Exact Enclosure diagram ID.")
    diagram_revision: int = Field(ge=1, description="Exact diagram revision containing the selected facet.")
    class_element_id: str = Field(min_length=1, description="Owning class depiction element ID.")
    member: DiagramMemberReference = Field(description="Exact revision-scoped member coordinate.")
    facet: DiagramFacet = Field(description="Type or complete result facet being selected.")


class OmittedDiagramFacet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    coordinate: DiagramFacetCoordinate = Field(description="Exact diagram facet intentionally omitted from assertions.")
    reason: str = Field(
        min_length=1, pattern=r"\S", description="Explicit reason for omitting this otherwise declared facet."
    )
