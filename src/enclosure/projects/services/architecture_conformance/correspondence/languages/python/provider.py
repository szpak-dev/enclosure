from dataclasses import dataclass

from modwire.application import FactCapability, SourceTupleElementMode
from wireup import injectable

from .......shared.contracts.correspondence import (
    ArraySourceTypeSelector,
    CorrespondenceRuleFamily,
    ExactSourceNames,
    LanguageRuleReference,
    NamedSourceTypeSelector,
    ProfileApplicability,
    RuleReference,
    SourceNameSelector,
    SourceTypeSelector,
    StructuralRuleReference,
    TupleSourceTypeSelector,
    TypeRuleReference,
    VersionConstraint,
    VersionIndependent,
)
from .......shared.contracts.universal import ModelIdentity, UniversalNamespace
from .......shared.contracts.vocabulary import ConstructorKind, PrimitiveKind
from ...catalogue.factory import CorrespondenceRuleFactory
from ...catalogue.model import CorrespondenceProfile, CorrespondenceRule, CorrespondenceRuleDefinition
from ...catalogue.revision import CorrespondenceRevisionService
from ...rules.projection.declaration import DeclarationProjectionRule
from ...rules.projection.generic import GenericTypeProjectionRule
from ...rules.projection.named import NamedTypeProjectionRule
from ...rules.projection.product import ProductTypeProjectionRule
from ...rules.projection.sequence import SequenceTypeProjectionRule
from ...rules.projection.signature import SignatureProjectionRule
from ..provider import LanguageProfileProvider
from .annotated import AnnotatedTypeProjectionRule
from .enum_member import EnumMemberProjectionRule
from .model import LanguageRuleKey, ProfileIdentity, ProfileVersion, RuleVersion, SourceName


@injectable(as_type=LanguageProfileProvider, qualifier=ProfileIdentity.LANGUAGE)
@dataclass(frozen=True)
class PythonProfileProvider(LanguageProfileProvider):
    rules: CorrespondenceRuleFactory
    revisions: CorrespondenceRevisionService

    def named_selector(self, *names: SourceName) -> SourceTypeSelector:
        return SourceTypeSelector(
            NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset(names))))
        )

    def profile(self) -> CorrespondenceProfile:
        rules: list[CorrespondenceRule] = []
        for name, primitive in (
            (SourceName.STR, PrimitiveKind.STRING),
            (SourceName.INT, PrimitiveKind.INTEGER),
            (SourceName.FLOAT, PrimitiveKind.REAL),
            (SourceName.BOOL, PrimitiveKind.BOOLEAN),
            (SourceName.BYTES, PrimitiveKind.BYTES),
        ):
            selector = self.named_selector(name)
            target = ModelIdentity(namespace=UniversalNamespace.CORE, key=primitive)
            rules.append(
                self.rules.create(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            TypeRuleReference(language=ProfileIdentity.LANGUAGE, selector=selector, target=target)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                        capabilities=(FactCapability.TYPE_REFERENCES,),
                    ),
                    NamedTypeProjectionRule(selector, target),
                )
            )
        for name, constructor in (
            (SourceName.LIST, ConstructorKind.SEQUENCE),
            (SourceName.SEQUENCE_CLASS, ConstructorKind.SEQUENCE),
            (SourceName.SET, ConstructorKind.SET),
            (SourceName.FROZENSET, ConstructorKind.SET),
            (SourceName.DICT, ConstructorKind.MAP),
            (SourceName.MAPPING_CLASS, ConstructorKind.MAP),
        ):
            selector = self.named_selector(name)
            target = ModelIdentity(namespace=UniversalNamespace.CORE, key=constructor)
            rules.append(
                self.rules.create(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            TypeRuleReference(language=ProfileIdentity.LANGUAGE, selector=selector, target=target)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                        capabilities=(FactCapability.TYPE_REFERENCES,),
                    ),
                    GenericTypeProjectionRule(selector, target),
                )
            )
        array_selector = SourceTypeSelector(ArraySourceTypeSelector())
        product_selector = SourceTypeSelector(TupleSourceTypeSelector(element_mode=SourceTupleElementMode.FIXED))
        repeated_selector = SourceTypeSelector(TupleSourceTypeSelector(element_mode=SourceTupleElementMode.REPEATED))
        sequence = ModelIdentity(namespace=UniversalNamespace.CORE, key=ConstructorKind.SEQUENCE)
        product = ModelIdentity(namespace=UniversalNamespace.CORE, key=ConstructorKind.PRODUCT)
        for selector, target, projection in (
            (array_selector, sequence, SequenceTypeProjectionRule(array_selector, sequence)),
            (product_selector, product, ProductTypeProjectionRule(product_selector, product)),
            (repeated_selector, sequence, SequenceTypeProjectionRule(repeated_selector, sequence)),
        ):
            rules.append(
                self.rules.create(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            TypeRuleReference(language=ProfileIdentity.LANGUAGE, selector=selector, target=target)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                        capabilities=(FactCapability.TYPE_REFERENCES,),
                    ),
                    projection,
                )
            )
        annotated = self.named_selector(
            SourceName.ANNOTATED, SourceName.TYPING_ANNOTATED, SourceName.EXTENSIONS_ANNOTATED
        )
        literal = self.named_selector(SourceName.LITERAL, SourceName.TYPING_LITERAL, SourceName.EXTENSIONS_LITERAL)
        for key, projection in (
            (LanguageRuleKey.ANNOTATED, AnnotatedTypeProjectionRule(annotated)),
            (LanguageRuleKey.ENUM_MEMBER, EnumMemberProjectionRule(literal)),
        ):
            rules.append(
                self.rules.create(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(LanguageRuleReference(language=ProfileIdentity.LANGUAGE, key=key)),
                        version=RuleVersion.CURRENT,
                        configuration={"selector": projection.selector.model_dump_json()},
                        capabilities=(FactCapability.TYPE_REFERENCES,),
                    ),
                    projection,
                )
            )
        no_result_names = frozenset((SourceName.NONE, SourceName.NONE_TYPE))
        for family, projection in (
            (CorrespondenceRuleFamily.DECLARATIONS, DeclarationProjectionRule()),
            (CorrespondenceRuleFamily.SIGNATURES, SignatureProjectionRule(no_result_names)),
        ):
            rules.append(
                self.rules.create(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            StructuralRuleReference(language=ProfileIdentity.LANGUAGE, family=family)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"no_result_names": sorted(no_result_names)},
                        capabilities=(FactCapability.SYMBOLS,),
                    ),
                    projection,
                )
            )
        applicability = ProfileApplicability(
            versions=VersionConstraint(VersionIndependent()), dialects=VersionConstraint(VersionIndependent())
        )
        profile_rules = tuple(rules)
        return CorrespondenceProfile(
            revision=self.revisions.profile(
                ProfileIdentity.LANGUAGE, ProfileIdentity.LANGUAGE, ProfileVersion.CURRENT, applicability, profile_rules
            ),
            language=ProfileIdentity.LANGUAGE,
            applicability=applicability,
            rules=profile_rules,
        )
