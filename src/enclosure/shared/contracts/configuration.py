import hashlib
import json
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from .correspondence import LanguageScope, NominalCorrespondence
from .errors import ArchitectureContractError
from .vocabulary import VocabularyRevision


class CorrespondenceConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    model_revision: str = Field(min_length=1, description="Exact immutable universal model revision.")
    vocabulary_revision: VocabularyRevision = Field(description="Version fixing the universal vocabulary meanings.")
    scopes: tuple[LanguageScope, ...] = Field(
        min_length=1, description="Explicit language scopes with pinned profiles."
    )
    nominal_bindings: tuple[NominalCorrespondence, ...] = Field(
        description="Accepted use-site nominal correspondences."
    )
    digest: str = Field(min_length=1, description="SHA-256 of the canonical configuration excluding this digest.")

    @model_validator(mode="after")
    def validate_configuration(self) -> Self:
        scopes = {scope.key: scope for scope in self.scopes}
        if len(scopes) != len(self.scopes):
            raise ArchitectureContractError("Language scope keys must be unique.")
        ids = {binding.id for binding in self.nominal_bindings}
        references = {(binding.source, binding.profile) for binding in self.nominal_bindings}
        if len(ids) != len(self.nominal_bindings) or len(references) != len(self.nominal_bindings):
            raise ArchitectureContractError("Nominal binding IDs and scoped source references must be unique.")
        for binding in self.nominal_bindings:
            if binding.source.scope_key not in scopes:
                raise ArchitectureContractError("Nominal binding references an unknown scope.")
            scope = scopes[binding.source.scope_key]
            if binding.profile != scope.profile or not binding.source.path.is_within(scope.root):
                raise ArchitectureContractError("Nominal binding must use its owning scope and pinned profile.")
        payload: JsonValue = {
            "model_revision": self.model_revision,
            "vocabulary_revision": self.vocabulary_revision,
            "scopes": [scope.model_dump_json() for scope in sorted(self.scopes, key=lambda item: item.key)],
            "nominal_bindings": [
                item.model_dump_json() for item in sorted(self.nominal_bindings, key=lambda item: item.id)
            ],
        }
        expected = hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
        if self.digest != expected:
            raise ArchitectureContractError("Correspondence configuration digest does not match its content.")
        return self
