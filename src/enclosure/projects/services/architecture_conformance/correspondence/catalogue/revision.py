import hashlib
import json
from dataclasses import dataclass

from pydantic import JsonValue
from wireup import injectable

from ......shared.contracts.correspondence import ProfileApplicability, ProfileRevision, RuleRevision
from .model import CorrespondenceRule, CorrespondenceRuleDefinition


@injectable
@dataclass(frozen=True)
class CorrespondenceRevisionService:
    def rule(self, definition: CorrespondenceRuleDefinition) -> RuleRevision:
        payload: JsonValue = {
            "reference": definition.reference.model_dump_json(),
            "version": definition.version,
            "configuration": definition.configuration,
            "source": definition.source.model_dump_json(),
            "capabilities": sorted(definition.capabilities),
            "projection_fidelity": definition.projection_fidelity,
            "realization_fidelity": definition.realization_fidelity,
            "round_trip": definition.round_trip,
        }
        return RuleRevision(reference=definition.reference, version=definition.version, digest=self.digest(payload))

    def profile(
        self,
        profile_id: str,
        language: str,
        version: str,
        applicability: ProfileApplicability,
        rules: tuple[CorrespondenceRule, ...],
    ) -> ProfileRevision:
        payload: JsonValue = {
            "profile_id": profile_id,
            "language": language,
            "version": version,
            "applicability": applicability.model_dump_json(),
            "rules": sorted(rule.revision.model_dump_json() for rule in rules),
        }
        return ProfileRevision(profile_id=profile_id, version=version, digest=self.digest(payload))

    def digest(self, payload: JsonValue) -> str:
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        ).hexdigest()
