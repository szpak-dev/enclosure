from dataclasses import dataclass

from wireup import injectable

from ....shared.contracts.architecture import ArchitectureContractUnitInput
from ....shared.contracts.correspondence import LanguageScope, NominalCorrespondence
from ....shared.contracts.errors import UniversalContractError
from ....shared.contracts.universal import TypeDeclarationKind
from ....shared.contracts.vocabulary import UniversalVocabulary
from ...errors import ProjectsError
from ..architecture_conformance.correspondence.catalogue.service import CorrespondenceCatalogue


@injectable
@dataclass(frozen=True)
class CorrespondenceValidator:
    catalogue: CorrespondenceCatalogue

    def validate(self, unit: ArchitectureContractUnitInput) -> None:
        configuration = unit.correspondence
        model = unit.authoring.model
        if configuration.model_revision != model.revision:
            raise ProjectsError("Correspondence and authoring must pin the same universal model.")
        try:
            UniversalVocabulary(revision=configuration.vocabulary_revision).validate(model)
        except UniversalContractError as error:
            raise ProjectsError(str(error)) from error
        for scope in configuration.scopes:
            self.validate_scope(scope)
        for binding in configuration.nominal_bindings:
            self.validate_binding(binding, unit)

    def validate_scope(self, scope: LanguageScope) -> None:
        profile = self.catalogue.get(scope.profile)
        if not profile.applicable(scope):
            raise ProjectsError(f"The profile does not apply to language scope {scope.key!r}.")

    def validate_binding(self, binding: NominalCorrespondence, unit: ArchitectureContractUnitInput) -> None:
        source = binding.source
        scope = next(item for item in unit.correspondence.scopes if item.key == source.scope_key)
        if (
            not binding.id.strip()
            or source.path == scope.root
            or not source.name.strip()
            or not source.owners
            or any(not name.strip() for name in source.owners)
        ):
            raise ProjectsError(f"Nominal binding {binding.id!r} requires an exact source reference.")
        target = binding.universal_identity
        model = unit.authoring.model
        if target not in model.by_identity or model.resolve(target).kind != TypeDeclarationKind.NOMINAL:
            raise ProjectsError(f"Nominal binding {binding.id!r} must target a registered nominal declaration.")
        if source.name in self.catalogue.get(binding.profile).by_name:
            raise ProjectsError(f"Nominal binding {binding.id!r} conflicts with a profile mapping.")
