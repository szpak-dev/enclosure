from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel

from .path import RelativeSourcePath
from .universal import ModelIdentity, TypeReference, UniversalContractModel


class TypeRequirementKind(StrEnum):
    NOT_ASSERTED = "not_asserted"
    ASSERTED = "asserted"


class ResultRequirementKind(StrEnum):
    NOT_ASSERTED = "not_asserted"
    VALUE = "value"
    NO_VALUE = "no_value"


class TypeNotAsserted(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[TypeRequirementKind.NOT_ASSERTED] = Field(
        default=TypeRequirementKind.NOT_ASSERTED, description="The type facet is explicitly omitted."
    )


class AssertedType(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[TypeRequirementKind.ASSERTED] = Field(
        default=TypeRequirementKind.ASSERTED, description="The universal type must be verified."
    )
    reference: TypeReference = Field(description="Required recursive universal type.")


class TypeRequirement(RootModel[Annotated[TypeNotAsserted | AssertedType, Field(discriminator="kind")]]):
    model_config = ConfigDict(frozen=True)


class ResultNotAsserted(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ResultRequirementKind.NOT_ASSERTED] = Field(
        default=ResultRequirementKind.NOT_ASSERTED, description="Result facets are explicitly omitted."
    )


class ResultValue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ResultRequirementKind.VALUE] = Field(
        default=ResultRequirementKind.VALUE, description="A result value with an asserted type is required."
    )
    type: TypeReference = Field(description="Required universal result type.")


class NoResultValue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal[ResultRequirementKind.NO_VALUE] = Field(
        default=ResultRequirementKind.NO_VALUE, description="Positive evidence of no result value is required."
    )


class ResultRequirement(
    RootModel[Annotated[ResultNotAsserted | ResultValue | NoResultValue, Field(discriminator="kind")]]
):
    model_config = ConfigDict(frozen=True)


class PropertyContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(min_length=1, description="Exact required property name.")
    type: TypeRequirement = Field(description="Asserted or explicitly omitted property type.")


class ParameterContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    position: int = Field(ge=0, description="Zero-based position in the required parameter sequence.")
    name: str = Field(min_length=1, description="Exact required parameter name.")
    type: TypeRequirement = Field(description="Asserted or explicitly omitted parameter type.")


class OperationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    position: int = Field(ge=0, description="Revision-scoped position of the operation in its diagram class.")
    name: str = Field(min_length=1, description="Exact required operation name.")
    parameters: tuple[ParameterContract, ...] = Field(description="Ordered required parameters.")
    result: ResultRequirement = Field(description="Required value, no-result or explicitly omitted result.")


class DeclarationContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    identity: ModelIdentity = Field(description="Registered nominal identity of the depicted declaration.")
    name: str = Field(min_length=1, description="Exact required class name.")
    properties: tuple[PropertyContract, ...] = Field(description="Properties asserted by this independent view.")
    operations: tuple[OperationContract, ...] = Field(description="Operations asserted by this independent view.")


class DeclarationViewContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    element_id: str = Field(min_length=1, description="Exact class element ID within the owning diagram.")
    declaration: DeclarationContract = Field(description="Universal declaration requirements of this view.")


class FileContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    element_id: str = Field(min_length=1, description="Exact file element ID within its TreeView.")
    path: RelativeSourcePath = Field(description="Root-relative POSIX path explicitly declared by the TreeView.")


class TreeStructureContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    files: tuple[FileContract, ...] = Field(description="Explicitly declared TreeView files.")


class ClassStructureContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    model: UniversalContractModel = Field(description="Exact immutable universal model used for compilation.")
    views: tuple[DeclarationViewContract, ...] = Field(
        description="Independent class depictions and their requirements."
    )
