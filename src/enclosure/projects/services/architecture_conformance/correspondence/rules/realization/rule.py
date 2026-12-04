import json
from abc import ABC, abstractmethod
from hashlib import sha256

from pydantic import JsonValue

from .......shared.contracts.correspondence import CorrespondenceContext, RuleRevision, SourceRepresentation
from .......shared.contracts.realization import (
    AdmissibleRealizations,
    RealizationCandidate,
    RealizationProvenance,
    RealizationRequirementReference,
    RealizationResult,
    UniversalRequirements,
)
from .......shared.contracts.universal import TypeReference
from .resolver import TypeRealizationResolver


class RealizationRule(ABC):
    revision: RuleRevision

    @abstractmethod
    def plan(
        self,
        requirements: UniversalRequirements,
        context: CorrespondenceContext,
        resolver: TypeRealizationResolver,
    ) -> RealizationResult: ...

    @abstractmethod
    def plan_type(
        self,
        reference: TypeReference,
        requirement: RealizationRequirementReference,
        context: CorrespondenceContext,
        resolver: TypeRealizationResolver,
    ) -> RealizationResult: ...

    def provenance(self, context: CorrespondenceContext) -> RealizationProvenance:
        return RealizationProvenance(
            configuration_digest=context.configuration_digest,
            model_revision=context.model.revision,
            profiles=(context.profile,),
            rules=(self.revision,),
            nominal_binding_ids=(),
        )

    def digest(self, payload: JsonValue) -> str:
        return sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest()

    def candidate(
        self,
        requirement: RealizationRequirementReference,
        representation: SourceRepresentation,
    ) -> RealizationCandidate:
        return RealizationCandidate(
            requirement=requirement,
            rule=self.revision,
            representation=representation,
            preserved=(requirement.coordinate.facet,),
            unresolved=(),
        )

    def empty(self, digest: str, context: CorrespondenceContext) -> RealizationResult:
        return RealizationResult(
            AdmissibleRealizations(
                requirements_digest=digest,
                provenance=RealizationProvenance(
                    configuration_digest=context.configuration_digest,
                    model_revision=context.model.revision,
                    profiles=(context.profile,),
                    rules=(),
                    nominal_binding_ids=(),
                ),
                candidates=(),
            )
        )

    def merge(
        self,
        digest: str,
        context: CorrespondenceContext,
        results: tuple[RealizationResult, ...],
    ) -> RealizationResult:
        return self.empty(digest, context).merge(results)
