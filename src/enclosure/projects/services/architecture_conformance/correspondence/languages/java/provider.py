from dataclasses import dataclass

from wireup import injectable

from .......shared.contracts.vocabulary import ConstructorKind, PrimitiveKind
from ...catalogue.factory import CorrespondenceRuleFactory
from ...catalogue.model import CorrespondenceProfile
from ..provider import LanguageProfileProvider
from .model import ProfileIdentity, ProfileVersion, RuleVersion, SourceName


@injectable(as_type=LanguageProfileProvider, qualifier=ProfileIdentity.LANGUAGE)
@dataclass(frozen=True)
class JavaProfileProvider(LanguageProfileProvider):
    rules: CorrespondenceRuleFactory

    def profile(self) -> CorrespondenceProfile:
        return self.rules.profile(
            ProfileIdentity.LANGUAGE,
            ProfileVersion.CURRENT,
            RuleVersion.CURRENT,
            (
                (SourceName.STRING_CLASS, PrimitiveKind.STRING),
                (SourceName.INT, PrimitiveKind.INTEGER),
                (SourceName.INTEGER_CLASS, PrimitiveKind.INTEGER),
                (SourceName.FLOAT, PrimitiveKind.REAL),
                (SourceName.DOUBLE, PrimitiveKind.REAL),
                (SourceName.BOOLEAN, PrimitiveKind.BOOLEAN),
                (SourceName.BOOLEAN_CLASS, PrimitiveKind.BOOLEAN),
                (SourceName.LIST_CLASS, ConstructorKind.SEQUENCE),
                (SourceName.SET_CLASS, ConstructorKind.SET),
                (SourceName.MAP_CLASS, ConstructorKind.MAP),
            ),
        )
