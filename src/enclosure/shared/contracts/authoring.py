from enum import IntEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .errors import UniversalContractError
from .universal import ModelIdentity, TypeDeclaration, TypeDeclarationKind, UniversalContractModel, VocabularyRevision


class AuthoringContentLimit(IntEnum):
    DEFAULT = 2048
    MAXIMUM = 4096


class AuthoringContentPage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: str = Field(description="Exact model or authoring-context revision served by this page.")
    offset: int = Field(description="Starting character offset.")
    limit: int = Field(description="Maximum characters requested for this page.")
    total_characters: int = Field(description="Complete serialized document length.")
    content: str = Field(description="Exact bounded portion of the canonical JSON document.")
    has_more: bool = Field(description="Whether the document continues beyond this page.")
    next_offset: int = Field(description="Character offset for the next page.")


class DeclarationModelBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    diagram_id: str = Field(min_length=1, description="Enclosure diagram ID owning the class depiction.")
    class_element_id: str = Field(min_length=1, description="Exact class element ID within the owning diagram.")
    identity: ModelIdentity = Field(description="Registered nominal identity assigned to this depiction.")


class DiagramAuthoringContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    revision: str = Field(min_length=1, description="Digest pinning the complete authoring context.")
    model: UniversalContractModel = Field(description="Immutable model governing this diagram set.")
    bindings: tuple[DeclarationModelBinding, ...] = Field(description="Explicit diagram/class-to-model assignments.")

    @model_validator(mode="after")
    def validate_bindings(self) -> Self:
        pairs = {(binding.diagram_id, binding.class_element_id) for binding in self.bindings}
        if len(pairs) != len(self.bindings):
            raise UniversalContractError("Duplicate diagram/class binding.")
        for binding in self.bindings:
            if self.model.resolve(binding.identity).kind != TypeDeclarationKind.NOMINAL:
                raise UniversalContractError("Class depictions must bind to nominal declarations.")
        return self

    def identity(self, diagram_id: str, class_element_id: str) -> ModelIdentity:
        for binding in self.bindings:
            if binding.diagram_id == diagram_id and binding.class_element_id == class_element_id:
                return binding.identity
        raise UniversalContractError(f"Missing model binding for diagram {diagram_id!r}, class {class_element_id!r}.")


class PublishUniversalModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    vocabulary_revision: VocabularyRevision = Field(description="Exact core vocabulary for the new model.")
    types: tuple[TypeDeclaration, ...] = Field(description="Complete universal type registry to publish immutably.")


class BindAuthoringModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    expected_context_revision: str = Field(min_length=1, description="Exact context revision to replace.")
    model_revision: str = Field(min_length=1, description="Exact immutable universal model revision to bind.")
    bindings: tuple[DeclarationModelBinding, ...] = Field(description="Complete replacement of depiction bindings.")
