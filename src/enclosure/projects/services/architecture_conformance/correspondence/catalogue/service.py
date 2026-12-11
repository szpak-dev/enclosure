import hashlib
import json
from dataclasses import dataclass
from functools import cached_property

from modwire.application import FactCapability, SourceTupleElementMode
from pydantic import JsonValue
from wireup import injectable

from ......shared.contracts.correspondence import (
    ArraySourceRepresentation,
    ArraySourceTypeSelector,
    CorrespondenceLanguage,
    CorrespondenceRuleFamily,
    CorrespondenceVersion,
    ExactSourceNames,
    MappingFidelity,
    NamedSourceRepresentation,
    NamedSourceTypeSelector,
    NominalCorrespondence,
    NominalRuleReference,
    NoResultSourceRepresentation,
    ProfileApplicability,
    ProfileRevision,
    RoundTripGuarantee,
    RuleReference,
    RuleRevision,
    SourceBuiltinName,
    SourceNameSelector,
    SourceRepresentation,
    SourceRepresentationKind,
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
from ......shared.contracts.universal import ModelIdentity, UniversalNamespace
from ......shared.contracts.vocabulary import ConstructorKind, PrimitiveKind
from .....errors import UnsupportedCorrespondenceProfile
from ..rules.model import (
    ProjectionSupport,
    RealizationSupport,
    SupportedProjection,
    SupportedRealization,
    UnsupportedRealizationRule,
)
from ..rules.projection.annotated import AnnotatedTypeProjectionRule
from ..rules.projection.declaration import DeclarationProjectionRule
from ..rules.projection.generic import GenericTypeProjectionRule
from ..rules.projection.named import NamedTypeProjectionRule
from ..rules.projection.product import ProductTypeProjectionRule
from ..rules.projection.rule import ProjectionRule
from ..rules.projection.sequence import SequenceTypeProjectionRule
from ..rules.projection.signature import SignatureProjectionRule
from ..rules.realization.no_result import NoResultRealizationRule
from ..rules.realization.nominal import NominalRealizationRule
from ..rules.realization.structural import StructuralRealizationRule
from .model import CorrespondenceProfile, CorrespondenceRule


@injectable
@dataclass(frozen=True)
class CorrespondenceCatalogue:
    @cached_property
    def profiles(self) -> tuple[CorrespondenceProfile, ...]:
        return tuple(self.profile(language) for language in CorrespondenceLanguage)

    def get(self, revision: ProfileRevision) -> CorrespondenceProfile:
        for profile in self.profiles:
            if profile.revision == revision:
                return profile
        raise UnsupportedCorrespondenceProfile("The exact correspondence profile revision is unavailable.")

    def profile(self, language: CorrespondenceLanguage) -> CorrespondenceProfile:
        scalar_names: dict[CorrespondenceLanguage, tuple[tuple[SourceBuiltinName, PrimitiveKind], ...]] = {
            CorrespondenceLanguage.PYTHON: (
                (SourceBuiltinName.STR, PrimitiveKind.STRING),
                (SourceBuiltinName.INT, PrimitiveKind.INTEGER),
                (SourceBuiltinName.FLOAT, PrimitiveKind.REAL),
                (SourceBuiltinName.BOOL, PrimitiveKind.BOOLEAN),
                (SourceBuiltinName.BYTES, PrimitiveKind.BYTES),
            ),
            CorrespondenceLanguage.TYPESCRIPT: (
                (SourceBuiltinName.STRING, PrimitiveKind.STRING),
                (SourceBuiltinName.NUMBER, PrimitiveKind.REAL),
                (SourceBuiltinName.BOOLEAN, PrimitiveKind.BOOLEAN),
            ),
            CorrespondenceLanguage.PHP: (
                (SourceBuiltinName.STRING, PrimitiveKind.STRING),
                (SourceBuiltinName.INT, PrimitiveKind.INTEGER),
                (SourceBuiltinName.INTEGER, PrimitiveKind.INTEGER),
                (SourceBuiltinName.FLOAT, PrimitiveKind.REAL),
                (SourceBuiltinName.BOOL, PrimitiveKind.BOOLEAN),
            ),
            CorrespondenceLanguage.JAVA: (
                (SourceBuiltinName.STRING_CLASS, PrimitiveKind.STRING),
                (SourceBuiltinName.INT, PrimitiveKind.INTEGER),
                (SourceBuiltinName.INTEGER_CLASS, PrimitiveKind.INTEGER),
                (SourceBuiltinName.FLOAT, PrimitiveKind.REAL),
                (SourceBuiltinName.DOUBLE, PrimitiveKind.REAL),
                (SourceBuiltinName.BOOLEAN, PrimitiveKind.BOOLEAN),
                (SourceBuiltinName.BOOLEAN_CLASS, PrimitiveKind.BOOLEAN),
            ),
            CorrespondenceLanguage.RUBY: (
                (SourceBuiltinName.STRING_CLASS, PrimitiveKind.STRING),
                (SourceBuiltinName.INTEGER_CLASS, PrimitiveKind.INTEGER),
                (SourceBuiltinName.FLOAT_CLASS, PrimitiveKind.REAL),
                (SourceBuiltinName.TRUE_CLASS, PrimitiveKind.BOOLEAN),
                (SourceBuiltinName.FALSE_CLASS, PrimitiveKind.BOOLEAN),
            ),
        }
        generic_names: dict[CorrespondenceLanguage, tuple[tuple[SourceBuiltinName, ConstructorKind], ...]] = {
            CorrespondenceLanguage.PYTHON: (
                (SourceBuiltinName.LIST, ConstructorKind.SEQUENCE),
                (SourceBuiltinName.SEQUENCE_CLASS, ConstructorKind.SEQUENCE),
                (SourceBuiltinName.SET, ConstructorKind.SET),
                (SourceBuiltinName.FROZENSET, ConstructorKind.SET),
                (SourceBuiltinName.DICT, ConstructorKind.MAP),
                (SourceBuiltinName.MAPPING_CLASS, ConstructorKind.MAP),
            ),
            CorrespondenceLanguage.TYPESCRIPT: (
                (SourceBuiltinName.ARRAY_CLASS, ConstructorKind.SEQUENCE),
                (SourceBuiltinName.SET_CLASS, ConstructorKind.SET),
                (SourceBuiltinName.MAP_CLASS, ConstructorKind.MAP),
            ),
            CorrespondenceLanguage.PHP: (),
            CorrespondenceLanguage.JAVA: (
                (SourceBuiltinName.LIST_CLASS, ConstructorKind.SEQUENCE),
                (SourceBuiltinName.SET_CLASS, ConstructorKind.SET),
                (SourceBuiltinName.MAP_CLASS, ConstructorKind.MAP),
            ),
            CorrespondenceLanguage.RUBY: (
                (SourceBuiltinName.ARRAY_CLASS, ConstructorKind.SEQUENCE),
                (SourceBuiltinName.HASH_CLASS, ConstructorKind.MAP),
            ),
        }
        rules: list[CorrespondenceRule] = []
        for name, primitive in scalar_names[language]:
            selector = SourceTypeSelector(
                NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset((name,)))))
            )
            target = ModelIdentity(namespace=UniversalNamespace.CORE, key=primitive)
            rules.append(
                self.type_rule(
                    RuleReference(
                        TypeRuleReference(
                            language=language,
                            selector=selector,
                            target=target,
                        )
                    ),
                    NamedTypeProjectionRule(selector, target),
                    target,
                    SourceRepresentation(NamedSourceRepresentation(name=name, arguments=())),
                    {"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                )
            )
        arities = {ConstructorKind.SEQUENCE: 1, ConstructorKind.SET: 1, ConstructorKind.MAP: 2}
        for name, constructor in generic_names[language]:
            selector = SourceTypeSelector(
                NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset((name,)))))
            )
            target = ModelIdentity(namespace=UniversalNamespace.CORE, key=constructor)
            source = SourceRepresentation(
                NamedSourceRepresentation(
                    name=name,
                    arguments=tuple(
                        SourceRepresentation(TypeArgumentSourceRepresentation(position=position))
                        for position in range(arities[constructor])
                    ),
                )
            )
            rules.append(
                self.type_rule(
                    RuleReference(
                        TypeRuleReference(
                            language=language,
                            selector=selector,
                            target=target,
                        )
                    ),
                    GenericTypeProjectionRule(selector, target),
                    target,
                    source,
                    {"selector": selector.model_dump_json(), "target": target.model_dump_json()},
                )
            )
        array_selector = SourceTypeSelector(ArraySourceTypeSelector())
        product_selector = SourceTypeSelector(TupleSourceTypeSelector(element_mode=SourceTupleElementMode.FIXED))
        repeated_selector = SourceTypeSelector(TupleSourceTypeSelector(element_mode=SourceTupleElementMode.REPEATED))
        sequence = ModelIdentity(namespace=UniversalNamespace.CORE, key=ConstructorKind.SEQUENCE)
        product = ModelIdentity(namespace=UniversalNamespace.CORE, key=ConstructorKind.PRODUCT)
        unsupported = SourceRepresentation(
            UnsupportedSourceRepresentation(reason=UnverifiedReason.UNSUPPORTED_SOURCE_FORM)
        )
        array = (
            SourceRepresentation(
                ArraySourceRepresentation(
                    element=SourceRepresentation(TypeArgumentSourceRepresentation(position=0)),
                    rank=1,
                )
            )
            if language in (CorrespondenceLanguage.TYPESCRIPT, CorrespondenceLanguage.JAVA)
            else unsupported
        )
        rules.extend(
            (
                self.type_rule(
                    RuleReference(
                        TypeRuleReference(
                            language=language,
                            selector=array_selector,
                            target=sequence,
                        )
                    ),
                    SequenceTypeProjectionRule(array_selector, sequence),
                    sequence,
                    array,
                    {"selector": array_selector.model_dump_json(), "target": sequence.model_dump_json()},
                ),
                self.type_rule(
                    RuleReference(
                        TypeRuleReference(
                            language=language,
                            selector=product_selector,
                            target=product,
                        )
                    ),
                    ProductTypeProjectionRule(product_selector, product),
                    product,
                    unsupported,
                    {"selector": product_selector.model_dump_json(), "target": product.model_dump_json()},
                ),
                self.type_rule(
                    RuleReference(TypeRuleReference(language=language, selector=repeated_selector, target=sequence)),
                    SequenceTypeProjectionRule(repeated_selector, sequence),
                    sequence,
                    unsupported,
                    {"selector": repeated_selector.model_dump_json(), "target": sequence.model_dump_json()},
                ),
            )
        )
        if language == CorrespondenceLanguage.PYTHON:
            selector = SourceTypeSelector(
                NamedSourceTypeSelector(
                    names=SourceNameSelector(
                        ExactSourceNames(
                            names=frozenset(
                                (
                                    SourceBuiltinName.ANNOTATED,
                                    SourceBuiltinName.TYPING_ANNOTATED,
                                    SourceBuiltinName.EXTENSIONS_ANNOTATED,
                                )
                            )
                        )
                    )
                )
            )
            capabilities = (FactCapability.TYPE_REFERENCES,)
            rules.append(
                CorrespondenceRule(
                    revision=self.revision(
                        RuleReference(
                            StructuralRuleReference(language=language, family=CorrespondenceRuleFamily.TYPE_ANNOTATIONS)
                        ),
                        {"selector": selector.model_dump_json()},
                        unsupported,
                        capabilities,
                        CorrespondenceVersion.V3,
                    ),
                    capabilities=capabilities,
                    projection=ProjectionSupport(SupportedProjection(AnnotatedTypeProjectionRule(selector))),
                    realization=RealizationSupport(
                        UnsupportedRealizationRule(UnverifiedReason.UNSUPPORTED_SOURCE_FORM)
                    ),
                    projection_fidelity=MappingFidelity.FACTS_PRESERVED,
                    realization_fidelity=MappingFidelity.UNSUPPORTED,
                    round_trip=RoundTripGuarantee.NOT_GUARANTEED,
                )
            )
        no_result_names = {
            CorrespondenceLanguage.PYTHON: frozenset((SourceBuiltinName.NONE, SourceBuiltinName.NONE_TYPE)),
            CorrespondenceLanguage.TYPESCRIPT: frozenset((SourceBuiltinName.VOID,)),
            CorrespondenceLanguage.PHP: frozenset((SourceBuiltinName.VOID,)),
            CorrespondenceLanguage.JAVA: frozenset((SourceBuiltinName.VOID,)),
            CorrespondenceLanguage.RUBY: frozenset(),
        }
        for family, projection in (
            (CorrespondenceRuleFamily.DECLARATIONS, DeclarationProjectionRule()),
            (CorrespondenceRuleFamily.SIGNATURES, SignatureProjectionRule(no_result_names[language])),
        ):
            supports_result = family == CorrespondenceRuleFamily.SIGNATURES and bool(no_result_names[language])
            source = SourceRepresentation(NoResultSourceRepresentation()) if supports_result else unsupported
            revision = self.revision(
                RuleReference(StructuralRuleReference(language=language, family=family)),
                {"no_result_names": sorted(no_result_names[language])},
                source,
                (FactCapability.SYMBOLS,),
            )
            realization = (
                RealizationSupport(
                    SupportedRealization(
                        NoResultRealizationRule(
                            source=NoResultSourceRepresentation(),
                            revision=revision,
                        )
                    )
                )
                if supports_result
                else RealizationSupport(UnsupportedRealizationRule(UnverifiedReason.NO_APPLICABLE_RULE))
            )
            rules.append(
                CorrespondenceRule(
                    revision=revision,
                    capabilities=(FactCapability.SYMBOLS,),
                    projection=ProjectionSupport(SupportedProjection(projection)),
                    realization=realization,
                    projection_fidelity=MappingFidelity.FACTS_PRESERVED,
                    realization_fidelity=MappingFidelity.FACTS_PRESERVED
                    if supports_result
                    else MappingFidelity.UNSUPPORTED,
                    round_trip=RoundTripGuarantee.NOT_GUARANTEED,
                )
            )
        applicability = ProfileApplicability(
            versions=VersionConstraint(VersionIndependent()), dialects=VersionConstraint(VersionIndependent())
        )
        version = CorrespondenceVersion.V3 if language == CorrespondenceLanguage.PYTHON else CorrespondenceVersion.V2
        payload: JsonValue = {
            "language": language,
            "version": version,
            "applicability": applicability.model_dump_json(),
            "rules": [item.revision.model_dump_json() for item in rules],
        }
        revision = ProfileRevision(profile_id=language, version=version, digest=self.digest(payload))
        return CorrespondenceProfile(
            revision=revision, language=language, applicability=applicability, rules=tuple(rules)
        )

    def type_rule(
        self,
        reference: RuleReference,
        projection: ProjectionRule,
        target: ModelIdentity,
        source: SourceRepresentation,
        configuration: JsonValue,
    ) -> CorrespondenceRule:
        capabilities = (FactCapability.TYPE_REFERENCES,)
        revision = self.revision(reference, configuration, source, capabilities)
        unsupported = source.root.kind == SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION
        realization = (
            RealizationSupport(UnsupportedRealizationRule(source.root.reason))
            if unsupported
            else RealizationSupport(
                SupportedRealization(StructuralRealizationRule(source=source, target=target, revision=revision))
            )
        )
        return CorrespondenceRule(
            revision=revision,
            capabilities=capabilities,
            projection=ProjectionSupport(SupportedProjection(projection)),
            realization=realization,
            projection_fidelity=MappingFidelity.FACTS_PRESERVED,
            realization_fidelity=MappingFidelity.UNSUPPORTED if unsupported else MappingFidelity.FACTS_PRESERVED,
            round_trip=RoundTripGuarantee.NOT_GUARANTEED,
        )

    def nominal(self, binding: NominalCorrespondence, arity: int) -> CorrespondenceRule:
        selector = SourceTypeSelector(
            NamedSourceTypeSelector(names=SourceNameSelector(ExactSourceNames(names=frozenset((binding.source.name,)))))
        )
        source = SourceRepresentation(
            NamedSourceRepresentation(
                name=binding.source.name,
                arguments=tuple(
                    SourceRepresentation(TypeArgumentSourceRepresentation(position=position))
                    for position in range(arity)
                ),
            )
        )
        capabilities = (FactCapability.TYPE_REFERENCES,)
        revision = self.revision(
            RuleReference(NominalRuleReference(binding_id=binding.id)),
            {"binding": binding.model_dump_json()},
            source,
            capabilities,
        )
        return CorrespondenceRule(
            revision=revision,
            capabilities=capabilities,
            projection=ProjectionSupport(
                SupportedProjection(GenericTypeProjectionRule(selector, binding.universal_identity))
            ),
            realization=RealizationSupport(
                SupportedRealization(
                    NominalRealizationRule(
                        source=source,
                        target=binding.universal_identity,
                        revision=revision,
                        site=binding.source,
                    )
                )
            ),
            projection_fidelity=MappingFidelity.FACTS_PRESERVED,
            realization_fidelity=MappingFidelity.FACTS_PRESERVED,
            round_trip=RoundTripGuarantee.NOT_GUARANTEED,
        )

    def revision(
        self,
        reference: RuleReference,
        configuration: JsonValue,
        source: SourceRepresentation,
        capabilities: tuple[FactCapability, ...],
        version: CorrespondenceVersion = CorrespondenceVersion.V2,
    ) -> RuleRevision:
        payload: JsonValue = {
            "reference": reference.model_dump_json(),
            "version": version,
            "configuration": configuration,
            "source": source.model_dump_json(),
            "capabilities": sorted(capabilities),
            "projection_fidelity": MappingFidelity.FACTS_PRESERVED,
            "realization_fidelity": MappingFidelity.UNSUPPORTED
            if source.root.kind == SourceRepresentationKind.UNSUPPORTEDSOURCEREPRESENTATION
            else MappingFidelity.FACTS_PRESERVED,
            "round_trip": RoundTripGuarantee.NOT_GUARANTEED,
        }
        return RuleRevision(
            reference=reference,
            version=version,
            digest=self.digest(payload),
        )

    def digest(self, payload: JsonValue) -> str:
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
