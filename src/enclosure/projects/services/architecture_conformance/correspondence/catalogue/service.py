from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property

from wireup import injectable

from ......shared.contracts.correspondence import ProfileRevision
from .....errors import ProjectsError, UnsupportedCorrespondenceProfile
from ..languages.provider import LanguageProfileProvider
from .model import CorrespondenceProfile


@injectable
@dataclass(frozen=True)
class CorrespondenceCatalogue:
    providers: Sequence[LanguageProfileProvider]

    @cached_property
    def profiles(self) -> dict[ProfileRevision, CorrespondenceProfile]:
        profiles: dict[ProfileRevision, CorrespondenceProfile] = {}
        identities: set[tuple[str, str]] = set()
        for provider in self.providers:
            profile = provider.profile()
            identity = (profile.revision.profile_id, profile.revision.version)
            if identity in identities:
                raise ProjectsError("Correspondence providers registered a conflicting profile identity.")
            identities.add(identity)
            profiles[profile.revision] = profile
        return profiles

    def get(self, revision: ProfileRevision) -> CorrespondenceProfile:
        try:
            return self.profiles[revision]
        except KeyError as error:
            raise UnsupportedCorrespondenceProfile(
                "The exact correspondence profile revision is unavailable."
            ) from error
