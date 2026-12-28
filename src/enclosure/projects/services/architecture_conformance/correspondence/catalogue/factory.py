from dataclasses import dataclass

from modwire.application import FactCapability
from wireup import injectable

from ......shared.contracts.correspondence import (
    ExactSourceNames,
    NamedSourceTypeSelector,
    ProfileApplicability,
    RuleReference,
    SourceNameSelector,
    SourceTypeSelector,
    TypeRuleReference,
    VersionConstraint,
    VersionIndependent,
)
from ......shared.contracts.universal import ModelIdentity, UniversalNamespace
from ......shared.contracts.vocabulary import ConstructorKind, PrimitiveKind
from .model import CorrespondenceProfile, CorrespondenceRuleDefinition, TypeMapping
from .revision import CorrespondenceRevisionService


@injectable
@dataclass(frozen=True)
class CorrespondenceRuleFactory:
    revisions: CorrespondenceRevisionService

    def mapping(self, language: str, version: str, name: str, target: ModelIdentity) -> TypeMapping:
        source = ExactSourceNames(names=frozenset((name,)))
        selector = SourceTypeSelector(NamedSourceTypeSelector(names=SourceNameSelector(source)))
        definition = CorrespondenceRuleDefinition(
            reference=RuleReference(TypeRuleReference(language=language, selector=selector, target=target)),
            version=version,
            configuration={"selector": selector.model_dump_json(), "target": target.model_dump_json()},
            capabilities=(FactCapability.TYPE_REFERENCES,),
        )
        return TypeMapping(revision=self.revisions.rule(definition), source=source, target=target)

    def profile(
        self,
        language: str,
        version: str,
        rule_version: str,
        names: tuple[tuple[str, PrimitiveKind | ConstructorKind], ...],
    ) -> CorrespondenceProfile:
        applicability = ProfileApplicability(
            versions=VersionConstraint(VersionIndependent()), dialects=VersionConstraint(VersionIndependent())
        )
        mappings = tuple(
            self.mapping(language, rule_version, name, ModelIdentity(namespace=UniversalNamespace.CORE, key=target))
            for name, target in names
        )
        return CorrespondenceProfile(
            revision=self.revisions.profile(language, language, version, applicability, mappings),
            language=language,
            applicability=applicability,
            mappings=mappings,
        )
