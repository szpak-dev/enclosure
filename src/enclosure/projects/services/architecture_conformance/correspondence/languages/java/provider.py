from dataclasses import dataclass

from modwire.application import FactCapability, SourceTupleElementMode
from wireup import injectable

from .......shared.contracts.correspondence import (
    ArraySourceRepresentation,
    ArraySourceTypeSelector,
    CorrespondenceRuleFamily,
    ExactSourceNames,
    MappingFidelity,
    NamedSourceRepresentation,
    NamedSourceTypeSelector,
    NoResultSourceRepresentation,
    ProfileApplicability,
    RoundTripGuarantee,
    RuleReference,
    SourceNameSelector,
    SourceRepresentation,
    SourceTypeSelector,
    StructuralRuleReference,
    TupleSourceTypeSelector,
    TypeArgumentSourceRepresentation,
    TypeRuleReference,
    UnsupportedSourceRepresentation,
    UnverifiedReason,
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
from .model import ProfileIdentity, ProfileVersion, RuleVersion, SourceName


@injectable(as_type=LanguageProfileProvider, qualifier=ProfileIdentity.LANGUAGE)
@dataclass(frozen=True)
class JavaProfileProvider(LanguageProfileProvider):
    rules: CorrespondenceRuleFactory
    revisions: CorrespondenceRevisionService

    def profile(self) -> CorrespondenceProfile:
        rules: list[CorrespondenceRule] = []
        for name, primitive in (
            (SourceName.STRING_CLASS, PrimitiveKind.STRING),
            (SourceName.INT, PrimitiveKind.INTEGER),
            (SourceName.INTEGER_CLASS, PrimitiveKind.INTEGER),
            (SourceName.FLOAT, PrimitiveKind.REAL),
            (SourceName.DOUBLE, PrimitiveKind.REAL),
            (SourceName.BOOLEAN, PrimitiveKind.BOOLEAN),
            (SourceName.BOOLEAN_CLASS, PrimitiveKind.BOOLEAN),
        ):
            selector = SourceTypeSelector(
                NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset((name,)))))
            )
            target = ModelIdentity(namespace=UniversalNamespace.CORE, key=primitive)
            rules.append(
                self.rules.type_rule(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            TypeRuleReference(language=ProfileIdentity.LANGUAGE, selector=selector, target=target)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                        source=SourceRepresentation(NamedSourceRepresentation(name=name, arguments=())),
                        capabilities=(FactCapability.TYPE_REFERENCES,),
                        projection_fidelity=MappingFidelity.FACTS_PRESERVED,
                        realization_fidelity=MappingFidelity.FACTS_PRESERVED,
                        round_trip=RoundTripGuarantee.NOT_GUARANTEED,
                    ),
                    NamedTypeProjectionRule(selector, target),
                    target,
                )
            )
        for name, constructor, arity in (
            (SourceName.LIST_CLASS, ConstructorKind.SEQUENCE, 1),
            (SourceName.SET_CLASS, ConstructorKind.SET, 1),
            (SourceName.MAP_CLASS, ConstructorKind.MAP, 2),
        ):
            selector = SourceTypeSelector(
                NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset((name,)))))
            )
            target = ModelIdentity(namespace=UniversalNamespace.CORE, key=constructor)
            rules.append(
                self.rules.type_rule(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            TypeRuleReference(language=ProfileIdentity.LANGUAGE, selector=selector, target=target)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                        source=SourceRepresentation(
                            NamedSourceRepresentation(
                                name=name,
                                arguments=tuple(
                                    SourceRepresentation(TypeArgumentSourceRepresentation(position=position))
                                    for position in range(arity)
                                ),
                            )
                        ),
                        capabilities=(FactCapability.TYPE_REFERENCES,),
                        projection_fidelity=MappingFidelity.FACTS_PRESERVED,
                        realization_fidelity=MappingFidelity.FACTS_PRESERVED,
                        round_trip=RoundTripGuarantee.NOT_GUARANTEED,
                    ),
                    GenericTypeProjectionRule(selector, target),
                    target,
                )
            )
        unsupported = SourceRepresentation(
            UnsupportedSourceRepresentation(reason=UnverifiedReason.UNSUPPORTED_SOURCE_FORM)
        )
        array_selector = SourceTypeSelector(ArraySourceTypeSelector())
        product_selector = SourceTypeSelector(TupleSourceTypeSelector(element_mode=SourceTupleElementMode.FIXED))
        repeated_selector = SourceTypeSelector(TupleSourceTypeSelector(element_mode=SourceTupleElementMode.REPEATED))
        sequence = ModelIdentity(namespace=UniversalNamespace.CORE, key=ConstructorKind.SEQUENCE)
        product = ModelIdentity(namespace=UniversalNamespace.CORE, key=ConstructorKind.PRODUCT)
        for selector, target, representation, projection, fidelity in (
            (
                array_selector,
                sequence,
                SourceRepresentation(
                    ArraySourceRepresentation(
                        element=SourceRepresentation(TypeArgumentSourceRepresentation(position=0)), rank=1
                    )
                ),
                SequenceTypeProjectionRule(array_selector, sequence),
                MappingFidelity.FACTS_PRESERVED,
            ),
            (
                product_selector,
                product,
                unsupported,
                ProductTypeProjectionRule(product_selector, product),
                MappingFidelity.UNSUPPORTED,
            ),
            (
                repeated_selector,
                sequence,
                unsupported,
                SequenceTypeProjectionRule(repeated_selector, sequence),
                MappingFidelity.UNSUPPORTED,
            ),
        ):
            rules.append(
                self.rules.type_rule(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            TypeRuleReference(language=ProfileIdentity.LANGUAGE, selector=selector, target=target)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                        source=representation,
                        capabilities=(FactCapability.TYPE_REFERENCES,),
                        projection_fidelity=MappingFidelity.FACTS_PRESERVED,
                        realization_fidelity=fidelity,
                        round_trip=RoundTripGuarantee.NOT_GUARANTEED,
                    ),
                    projection,
                    target,
                )
            )
        no_result_names = frozenset((SourceName.VOID,))
        for family, projection, representation, fidelity in (
            (
                CorrespondenceRuleFamily.DECLARATIONS,
                DeclarationProjectionRule(),
                SourceRepresentation(UnsupportedSourceRepresentation(reason=UnverifiedReason.NO_APPLICABLE_RULE)),
                MappingFidelity.UNSUPPORTED,
            ),
            (
                CorrespondenceRuleFamily.SIGNATURES,
                SignatureProjectionRule(no_result_names),
                SourceRepresentation(NoResultSourceRepresentation()),
                MappingFidelity.FACTS_PRESERVED,
            ),
        ):
            rules.append(
                self.rules.structural_rule(
                    CorrespondenceRuleDefinition(
                        reference=RuleReference(
                            StructuralRuleReference(language=ProfileIdentity.LANGUAGE, family=family)
                        ),
                        version=RuleVersion.CURRENT,
                        configuration={"no_result_names": sorted(no_result_names)},
                        source=representation,
                        capabilities=(FactCapability.SYMBOLS,),
                        projection_fidelity=MappingFidelity.FACTS_PRESERVED,
                        realization_fidelity=fidelity,
                        round_trip=RoundTripGuarantee.NOT_GUARANTEED,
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
