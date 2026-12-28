from dataclasses import dataclass

from wireup import injectable

from .......shared.contracts.vocabulary import ConstructorKind, PrimitiveKind
from ...catalogue.factory import CorrespondenceRuleFactory
from ...catalogue.model import CorrespondenceProfile
from ..provider import LanguageProfileProvider
from .model import ProfileIdentity, ProfileVersion, RuleVersion, SourceName


@injectable(as_type=LanguageProfileProvider, qualifier=ProfileIdentity.LANGUAGE)
@dataclass(frozen=True)
class PythonProfileProvider(LanguageProfileProvider):
    rules: CorrespondenceRuleFactory

    def profile(self) -> CorrespondenceProfile:
        return self.rules.profile(
            ProfileIdentity.LANGUAGE,
            ProfileVersion.CURRENT,
            RuleVersion.CURRENT,
            (
                (SourceName.STR, PrimitiveKind.STRING),
                (SourceName.INT, PrimitiveKind.INTEGER),
                (SourceName.FLOAT, PrimitiveKind.REAL),
                (SourceName.BOOL, PrimitiveKind.BOOLEAN),
                (SourceName.BYTES, PrimitiveKind.BYTES),
                (SourceName.LIST, ConstructorKind.SEQUENCE),
                (SourceName.SEQUENCE_CLASS, ConstructorKind.SEQUENCE),
                (SourceName.SET, ConstructorKind.SET),
                (SourceName.FROZENSET, ConstructorKind.SET),
                (SourceName.DICT, ConstructorKind.MAP),
                (SourceName.MAPPING_CLASS, ConstructorKind.MAP),
            ),
        )
