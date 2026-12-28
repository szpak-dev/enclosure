from dataclasses import dataclass

from wireup import injectable

from .......shared.contracts.vocabulary import ConstructorKind, PrimitiveKind
from ...catalogue.factory import CorrespondenceRuleFactory
from ...catalogue.model import CorrespondenceProfile
from ..provider import LanguageProfileProvider
from .model import ProfileIdentity, ProfileVersion, RuleVersion, SourceName


@injectable(as_type=LanguageProfileProvider, qualifier=ProfileIdentity.LANGUAGE)
@dataclass(frozen=True)
class RubyProfileProvider(LanguageProfileProvider):
    rules: CorrespondenceRuleFactory

    def profile(self) -> CorrespondenceProfile:
        return self.rules.profile(
            ProfileIdentity.LANGUAGE,
            ProfileVersion.CURRENT,
            RuleVersion.CURRENT,
            (
                (SourceName.STRING_CLASS, PrimitiveKind.STRING),
                (SourceName.INTEGER_CLASS, PrimitiveKind.INTEGER),
                (SourceName.FLOAT_CLASS, PrimitiveKind.REAL),
                (SourceName.TRUE_CLASS, PrimitiveKind.BOOLEAN),
                (SourceName.FALSE_CLASS, PrimitiveKind.BOOLEAN),
                (SourceName.ARRAY_CLASS, ConstructorKind.SEQUENCE),
                (SourceName.HASH_CLASS, ConstructorKind.MAP),
            ),
        )
